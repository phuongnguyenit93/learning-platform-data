# Mô tả message, timer, error và boundary event

Một quy trình nghiệp vụ không chỉ gồm các bước hoàn thành theo thứ tự. Nó còn có lúc phải chờ phản hồi, gặp sự cố hoặc xử lý điều xảy ra trong khi một công việc chưa kết thúc. BPMN cung cấp message event, timer event, error event và boundary event để diễn đạt các hành vi này, nhưng mỗi loại có ý nghĩa riêng.

Nếu nhầm message báo lỗi với BPMN error, mô hình có thể không bắt được phản hồi thực tế. Nếu gắn timer vào tác vụ gửi đã hoàn tất, mô hình có thể không theo dõi được quãng chờ phản hồi. Nếu dùng một boundary event ngắt hoạt động cho yêu cầu chỉ nhắc việc, quy trình có thể dừng chờ ngoài ý muốn.

Trong công việc BA, mục tiêu là làm rõ điều kiện kích hoạt, phạm vi tác động, dữ liệu liên kết và kết quả xử lý để người nghiệp vụ, phát triển và kiểm thử hiểu cùng một hành vi. Bài học dùng tình huống phân luồng phiếu làm ví dụ chính; các ví dụ hoàn tiền và giao hàng là những tình huống giả lập độc lập, không cộng dồn dữ liệu giữa các bài toán.

## 1. Tách loại sự kiện khỏi vị trí đặt sự kiện

Message, timer và error cho biết loại trigger hoặc kết quả. Boundary cho biết sự kiện được đặt ở biên một hoạt động để phản ứng trong khi hoạt động ấy còn đang chạy. Vì thế “message hay boundary?” không phải lúc nào cũng là hai lựa chọn loại trừ nhau: có thể có message boundary event hoặc timer boundary event.

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Loại sự kiện | Điều gì xảy ra? | Nhận thông điệp; tới hạn; phát sinh BPMN error |
| Vị trí | Nó bắt đầu process, xảy ra giữa luồng, kết thúc đường đi hay gắn trên hoạt động? | Message start; intermediate timer; error end; timer boundary |
| Hướng | Đang bắt/chờ hay phát ra? | Catching message và throwing message |
| Tác động | Hoạt động đang chạy có bị ngắt không? | Interrupting hoặc non-interrupting boundary event |
| Dữ liệu | Làm sao biết sự kiện thuộc trường hợp nào? | Mã phiếu, mã lần yêu cầu, mã vận đơn và mã sự kiện |

Không phải mọi loại event đều có đủ mọi vị trí và biến thể. Ví dụ timer là sự kiện bắt theo điều kiện thời gian; error boundary là cơ chế bắt BPMN error và mang tính ngắt hoạt động. Không chọn một biểu tượng rồi tùy ý đổi đường viền để tạo ra loại phần tử không có ngữ nghĩa phù hợp.

Khi mô tả một sự kiện, BA nên ghi tối thiểu: tên, điều kiện kích hoạt, hoạt động hoặc process liên quan, dữ liệu cần nhận diện, tác động lên công việc đang chạy và đường đi sau đó.

## 2. Message: trao đổi giữa các participant

Message event diễn đạt việc nhận hoặc phát một thông điệp. Trong collaboration, message flow thể hiện trao đổi giữa các participant ở các pool khác nhau. Sequence flow mô tả thứ tự điều khiển bên trong một process; không kéo nó xuyên pool để thay cho việc gửi yêu cầu.

### 2.1. Chọn đúng điểm nhận

| Trường hợp | Cách biểu diễn có thể phù hợp | Ý nghĩa |
|---|---|---|
| Thông điệp khởi tạo một trường hợp xử lý mới | Message start event | Bắt đầu process instance theo trigger nhận thông điệp |
| Một trường hợp đang hoạt động chờ thông điệp để tiếp tục | Intermediate catching message event | Instance hiện có chờ đúng thông điệp rồi đi tiếp |
| Cần mô hình hóa công việc nhận, có thể gắn sự kiện biên | Receive task | Hoạt động nhận được thể hiện như một task |
| Trong lúc một hoạt động đang chạy, có thể nhận một thông điệp tác động đến nó | Message boundary event phù hợp | Phản ứng trong phạm vi hoạt động còn hoạt động |

Intermediate message catch và receive task có thể phục vụ những mục đích gần nhau, nhưng không nên dùng liên tiếp để nhận cùng một thông điệp nếu yêu cầu chỉ có một lần nhận. Làm vậy dễ biến một phản hồi thành hai điều kiện nhận khác nhau.

Nếu một lượt gửi mới được coi là instance mới, dùng start theo phạm vi đó. Nếu đó là phản hồi cho một instance đang chờ, phải tiếp tục instance tương ứng. Không quyết định chỉ bằng việc tên thông điệp có chứa chữ “yêu cầu” hay “phản hồi”.

### 2.2. Chọn đúng điểm phát

Một intermediate throwing message event phát thông điệp rồi tiếp tục luồng. Message end event phát thông điệp đồng thời kết thúc đường đi. Send task mô tả công việc gửi ở mức hoạt động.

Ví dụ có thể mô hình hóa việc trả bổ sung bằng send task “Gửi yêu cầu bổ sung” rồi none end. Một cách khác, nếu mức chi tiết và mục tiêu phù hợp, là dùng message end biểu diễn gửi kết quả trả bổ sung. Không đặt cả hai để gửi cùng một thông báo nếu nghiệp vụ chỉ yêu cầu một lần gửi.

Gửi thành công không đồng nghĩa người nhận đã đọc, chấp nhận hoặc xử lý xong. Nếu quy trình cần chờ xác nhận, phải có hành vi nhận xác nhận riêng và quy định thông điệp nào được coi là xác nhận.

### 2.3. Tương quan: thông điệp này thuộc ai?

Một nhãn “Nhận kết quả” không đủ cho triển khai. Nếu có nhiều phiếu chờ đồng thời, phải biết phản hồi thuộc phiếu và lần yêu cầu nào.

Ví dụ giả lập một yêu cầu tra cứu chứng từ có:

| Trường dữ liệu | Vai trò |
|---|---|
| `requestId` | Nhận diện lần yêu cầu tra cứu |
| `formId` | Liên kết tới phiếu nghiệp vụ |
| `submissionId` | Phân biệt các lượt gửi hoặc bổ sung nếu phạm vi cần |
| `messageId` | Nhận diện một thông điệp theo hợp đồng trao đổi đã thống nhất |
| `result` | Kết quả nghiệp vụ hoặc trạng thái phản hồi theo đặc tả |

Tên trường trên chỉ là giả định minh họa hợp đồng dữ liệu. Khi áp dụng thực tế, cần dùng tên, phạm vi duy nhất và vòng đời định danh đã được xác nhận.

Mã phiếu có thể không đủ khi một phiếu có nhiều lần tra cứu. Một phản hồi của lần cũ không được tự gắn vào lần mới chỉ vì cùng mã phiếu. BA cần làm rõ cách nhận diện lần yêu cầu đang có hiệu lực và cách xử lý phản hồi đến muộn.

### 2.4. Gửi trùng không tự biến mất trên hình BPMN

Message event không tự bảo đảm một thông điệp chỉ gây tác động nghiệp vụ một lần. Cần đặc tả cách nhận diện gửi trùng, lưu dấu xử lý và phản hồi khi nhận lại cùng yêu cầu.

Ví dụ độc lập về hoàn tiền: đơn hàng 900.000 đồng có hai yêu cầu hoàn hợp lệ riêng biệt, lần lượt 300.000 và 200.000 đồng; yêu cầu thứ hai được gửi lại một lần với cùng định danh yêu cầu. Giả định cả hai yêu cầu duy nhất đã được thực hiện thành công và không có giao dịch khác.

- Có hai yêu cầu nghiệp vụ duy nhất nhưng ba lần nhận nếu tính cả lần gửi trùng.
- Tổng hoàn duy nhất là 300.000 + 200.000 = 500.000 đồng.
- Giá trị đơn còn lại sau hai lần hoàn là 400.000 đồng theo dữ kiện và giả định trên.
- Không hoàn thêm 200.000 đồng chỉ vì thông điệp của yêu cầu thứ hai được nhận lần nữa.

Hai thông điệp cùng số tiền chưa đủ chứng minh trùng. Ngược lại, cùng định danh nhưng nội dung khác cần được ghi nhận là bất nhất, không âm thầm ghi đè. Các kiểm soát này phải có trong yêu cầu và thiết kế dữ liệu; một catching event vẽ đúng không thay thế chúng.

## 3. Timer: điều kiện thời gian tạo ra hành vi gì?

Timer event biểu diễn một điều kiện thời gian. Điều cần mô tả là mốc bắt đầu tính, cách xác định thời gian và hành vi khi điều kiện thỏa mãn.

| Dạng thời gian | Câu hỏi cần làm rõ | Ví dụ giả lập |
|---|---|---|
| Thời điểm xác định | Thời điểm nào, múi giờ nào, có thay đổi theo lịch không? | Đợi tới một mốc đã được cấu hình |
| Khoảng thời gian | Tính từ khi nào, theo giờ liên tục hay lịch làm việc nào? | Chờ một khoảng kể từ lúc tác vụ nhận bắt đầu |
| Chu kỳ | Lặp thế nào, tối đa bao nhiêu lần, dừng khi nào? | Gửi nhắc theo chu kỳ nếu đã có yêu cầu được xác nhận |

Không suy ra lịch làm việc, ngày nghỉ, giới hạn nhắc hoặc SLA từ một giá trị thời gian đơn lẻ. Nếu yêu cầu nói “sau một ngày”, cần làm rõ đó là 24 giờ, ngày lịch hay ngày làm việc.

### 3.1. Timer trên luồng chính

Một intermediate catching timer trên sequence flow khiến luồng tới đó chờ điều kiện thời gian rồi tiếp tục. Nó phù hợp khi quy trình thực sự phải trì hoãn hoặc chờ thời điểm đó.

Nó không phù hợp chỉ vì báo cáo cho thấy thời gian chờ trung bình là 15 phút. Vẽ timer 15 phút tại đó có thể làm người đọc hiểu rằng mọi phiếu phải chờ đủ 15 phút, trong khi quan sát lịch sử không tạo ra quy tắc điều khiển như vậy.

### 3.2. Timer gắn trên hoạt động đang chờ

Nếu quy trình gửi yêu cầu rồi chờ phản hồi, một timer boundary nên gắn vào hoạt động hoặc subprocess bao phủ quãng chờ cần giám sát.

Ví dụ “Gửi yêu cầu tra cứu” hoàn tất lúc 09:00:01, còn phản hồi đến lúc 09:10. Timer gắn riêng trên send task đã hoàn tất không tiếp tục giám sát toàn bộ quãng chờ sau 09:00:01. Có thể dùng một hoạt động nhận hoặc subprocess bao gồm phần chờ, tùy mô hình và yêu cầu.

Timer boundary chỉ có thể kích hoạt trong khi hoạt động được gắn còn hoạt động. Khi hoạt động hoàn tất trước hạn, sự kiện biên đó không tiếp tục chờ để phát một nhánh mới cho hoạt động đã kết thúc.

### 3.3. Nhắc việc khác với hết hạn

Hai yêu cầu dưới đây dẫn tới hai mô hình khác nhau:

- “Tới hạn thì gửi nhắc nhưng vẫn chờ”: có thể dùng non-interrupting timer boundary trên hoạt động chờ.
- “Tới hạn thì dừng chờ và chuyển hướng xử lý”: có thể dùng interrupting timer boundary, cùng nhánh xử lý đã được xác nhận.

Nếu timer không ngắt đã tạo một nhánh gửi nhắc, nhánh đó là công việc riêng đã được khởi phát. Không tự giả định việc hoạt động chờ hoàn tất sẽ hủy mọi công việc nhắc đang chạy; muốn hành vi như vậy cần mô hình hoặc yêu cầu bổ sung phù hợp.

Cũng không tự coi timer một lần là lịch nhắc lặp. Nếu cần lặp, phải xác nhận chu kỳ, số lần, điều kiện dừng và cách tránh gửi nhiều lời nhắc ngoài ý muốn.

## 4. Error: phân biệt kết quả chưa đạt với cơ chế lỗi

BPMN error là một cơ chế biểu diễn và truyền lỗi trong phạm vi quy trình theo mô hình. Error end event có thể phát BPMN error; error boundary event trên hoạt động phù hợp có thể bắt lỗi từ hoạt động hoặc nội dung bên trong mà nó bao phủ, theo cấu hình bắt lỗi.

Một thông điệp phản hồi chứa `status = ERROR`, một mã HTTP lỗi hoặc một dòng log có chữ “error” không tự động trở thành BPMN error. Cần có ánh xạ hành vi trong triển khai hoặc trong đặc tả tác vụ: nhận gì, xác định lỗi nào, phát BPMN error nào và ai bắt nó.

### 4.1. Những tình huống cần tách riêng

| Tình huống | Cách hiểu nghiệp vụ | Cách mô hình hóa cần xem xét |
|---|---|---|
| Số tiền bằng 0 hoặc không nguyên | Không đạt điều kiện đầu vào đã biết | Tác vụ kiểm tra, gateway và nhánh xử lý theo quy tắc/giả định đã ghi |
| Tiền hợp lệ nhưng thiếu chứng từ | Kết quả kiểm tra hồ sơ dự kiến | Nhánh trả bổ sung trước khi chọn cấp |
| Không truy cập được nguồn chứng từ | Chưa xác định được hồ sơ đủ hay thiếu do sự cố | Luồng xử lý sự cố; có thể dùng BPMN error nếu thiết kế định nghĩa như vậy |
| Hệ thống ngoài gửi phản hồi báo lỗi | Một thông điệp được nhận | Nhận message rồi diễn giải; có thể ánh xạ sang BPMN error trong phần xử lý |
| Quá thời gian chờ nhưng chưa có phản hồi | Chưa biết kết quả | Timer và hành vi tiếp theo; không kết luận thiếu chứng từ hay giao dịch thất bại |

Một kết quả nghiệp vụ không thuận lợi vẫn có thể được mô hình hóa bằng cơ chế error trong một thiết kế cụ thể nếu có lý do rõ ràng. Điều cần tránh là mặc định mọi kết quả “không đạt” đều là lỗi kỹ thuật hoặc mọi sự cố đều có cùng một nhánh xử lý.

### 4.2. Định nghĩa lỗi bắt được

Giả sử bài tập bổ sung một thiết kế hư cấu: tác vụ “Tra cứu trạng thái chứng từ” phát BPMN error có mã `DOCUMENT_LOOKUP_UNAVAILABLE` khi không thể lấy kết quả do nguồn tra cứu không hoạt động. Error boundary tương ứng dẫn tới “Ghi nhận chưa xác minh được” và “Chuyển xử lý sự cố”.

Mã lỗi và cách xử lý này chỉ là giả định mô hình hóa. Nó không nằm trong quy tắc ngưỡng duyệt và không tự chỉ định một bộ phận có thẩm quyền mới.

BA cần làm rõ:

- Lỗi do hoạt động nào phát ra và trong điều kiện nào?
- Lỗi được nhận diện bằng định danh/mã nào trong thiết kế?
- Boundary event bắt một loại cụ thể hay bắt nhóm rộng hơn?
- Sau khi bắt, có còn đủ dữ liệu để đi tiếp không?
- Phải ghi trạng thái gì để phân biệt chưa xác minh với đã xác minh thiếu?
- Nếu không có nơi bắt phù hợp, hành vi dự kiến của nền tảng và quy trình là gì?

Không tự thêm “thử lại ba lần” hoặc “bỏ qua lỗi rồi chọn cấp” khi chưa có yêu cầu. Việc thử lại cần xét cả tính an toàn của tác vụ và nguy cơ tạo tác động trùng, nhất là khi phản hồi bị mất nhưng tác vụ bên ngoài có thể đã thành công.

### 4.3. Error không truyền qua pool bằng sequence flow

Nếu participant bên ngoài gặp lỗi, bên đó có thể gửi một message báo lỗi theo hợp đồng trao đổi. Bên nhận tiếp nhận message và xử lý nó. Không dùng error boundary ở pool bên nhận với giả định nó tự bắt mọi lỗi nội bộ của pool bên ngoài.

Nếu một tác vụ gọi dịch vụ hoặc adapter bên trong process ánh xạ thất bại thành BPMN error, error boundary có thể bắt theo thiết kế đó. Đây là quan hệ giữa triển khai tác vụ và mô hình lỗi, cần được mô tả; nó không phải tác dụng mặc định của việc vẽ một message flow.

## 5. Boundary event: gắn đúng phạm vi và chọn đúng tác động

Boundary event nằm trên biên task hoặc subprocess, có luồng đi ra cho nhánh xử lý và không nhận sequence flow đi vào. Nó không phải một bước tuần tự được nối sau tác vụ, cũng không gắn trực tiếp lên gateway hoặc một intermediate event.

| Đặc điểm | Interrupting boundary | Non-interrupting boundary |
|---|---|---|
| Viền | Liền | Nét đứt |
| Tác động lên hoạt động được gắn | Ngắt hoạt động khi sự kiện được bắt | Hoạt động tiếp tục |
| Luồng xử lý | Đi theo nhánh sự kiện sau khi ngắt | Tạo thêm nhánh xử lý trong lúc hoạt động gốc còn tiếp tục |
| Ví dụ phù hợp nếu được yêu cầu | Hết hạn chờ thì chuyển xác minh khác | Tới hạn nhắc nhưng vẫn chờ phản hồi |

Không phải mọi loại boundary event đều hỗ trợ cả hai cột. Error boundary là interrupting; không đổi nó thành non-interrupting chỉ bằng cách yêu cầu công cụ vẽ đường nét đứt. Nếu cần ghi cảnh báo mà vẫn để tác vụ tiếp tục, phải phân tích loại sự kiện và cơ chế phù hợp với yêu cầu đó.

### 5.1. Phạm vi gắn quyết định lỗi nào được quan sát

Nếu cần xử lý lỗi của một tác vụ tra cứu, gắn boundary vào tác vụ hoặc subprocess phù hợp bao phủ tác vụ đó. Nếu muốn xử lý lỗi của nhiều bước bên trong một subprocess, việc gắn ở biên subprocess có thể giúp biểu diễn một chính sách xử lý chung.

Không gắn boundary lên một hoạt động không liên quan chỉ để có chỗ đặt trên hình. Ví dụ lỗi tra cứu chứng từ không tự được bắt bởi error boundary gắn vào tác vụ “Phân công người duyệt” xảy ra sau đó.

Phạm vi còn ảnh hưởng đến điều bị ngắt: interrupting boundary trên một subprocess có thể ngắt các hoạt động còn chạy trong subprocess ấy. Vì vậy phải kiểm tra tác động trước khi gộp nhiều bước vào một subprocess có sự kiện biên.

### 5.2. Nhánh xử lý phải có kết quả rõ ràng

Nhánh boundary không chỉ cần một ô “Xử lý lỗi”. Nó cần giúp người đọc biết sau xử lý, quy trình:

- Kết thúc đoạn việc với trạng thái nào?
- Chuyển sang hoạt động xác minh khác?
- Chờ một thông điệp khác?
- Thử lại theo điều kiện đã được xác nhận?
- Hay phát lỗi lên một phạm vi bên ngoài?

Không phải bài toán nào cũng cần đủ các lựa chọn trên. Chọn một hành vi cụ thể có căn cứ, ghi điều chưa rõ và tránh nối lại vào đường thành công khi chưa khôi phục được điều kiện cần thiết.

## 6. Ví dụ chính: kiểm tra và phân luồng phiếu

### 6.1. Quy tắc phải giữ nguyên

Tình huống học tập giả lập cung cấp các quy tắc sau:

1. Trước tiên kiểm tra số tiền là số nguyên dương.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả để bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Không có danh mục chứng từ, thời hạn chờ, số lần thử lại, cơ chế gửi thông báo hoặc quyết định duyệt cuối cùng. Các nội dung đó không được tự biến thành chính sách đã xác nhận.

### 6.2. Luồng nghiệp vụ nền

Mô hình nền có thể được chuẩn bị bằng bảng logic sau, rồi đưa vào công cụ BPMN:

| Bước | Công việc hoặc điều kiện | Kết quả |
|---|---|---|
| 1 | Nhận một lượt gửi phiếu | Bắt đầu kiểm tra theo phạm vi đã chọn |
| 2 | Kiểm tra số tiền | Không hợp lệ: không chọn cấp, xử lý theo cách còn cần xác nhận; hợp lệ: bước 3 |
| 3 | Kiểm tra chứng từ | Thiếu: trả bổ sung; đủ: bước 4 |
| 4 | Xác định ngưỡng số tiền | Dưới 20 triệu: trưởng bộ phận; từ 20 triệu: giám đốc |
| 5 | Phân công theo cấp được xác định | Kết thúc đoạn phân luồng, chưa phải đã duyệt |

Nếu số tiền là 25 triệu nhưng thiếu chứng từ, không đi tới quyết định chọn giám đốc trước khi trả bổ sung. Nếu số tiền bằng 0, không đi tới bước kiểm tra chứng từ như thể điều kiện tiền đã đạt.

### 6.3. Thêm sự cố tra cứu mà không làm sai quy tắc

Giả định riêng cho bản mô hình thảo luận: việc kiểm tra chứng từ cần tra cứu một nguồn dữ liệu. Tác vụ tra cứu có thể trả kết quả đủ/thiếu hoặc phát BPMN error `DOCUMENT_LOOKUP_UNAVAILABLE` theo thiết kế hư cấu tại phần 4.

```text
Nhận lượt gửi
  → Kiểm tra số tiền
  → Tiền hợp lệ?
      Không: dừng trước chọn cấp; cách xử lý cần xác nhận
      Có: Tra cứu và kiểm tra chứng từ
              Kết quả đủ: chọn cấp theo ngưỡng
              Kết quả thiếu: trả bổ sung trước chọn cấp
              Error boundary:
                  ghi nhận chưa xác minh được
                  → chuyển xử lý sự cố theo phương án cần xác nhận
```

Đoạn trên là mô tả logic bằng văn bản, không phải một sơ đồ BPMN hoàn chỉnh. Khi vẽ, error boundary phải gắn trên hoạt động hoặc subprocess thật sự bao phủ tác vụ có thể phát lỗi; gateway đủ/thiếu chỉ được đi tới khi có kết quả kiểm tra đáng tin cậy.

Trạng thái “không tra cứu được” không có nghĩa “thiếu chứng từ” và cũng không có nghĩa “đủ chứng từ”. Trong cả hai trường hợp chưa xác định, không được dùng mặc định để bỏ qua điều kiện rồi phân công cấp duyệt.

### 6.4. Thêm chờ bổ sung theo một phạm vi khác

Giả định bổ sung của phương án minh họa: instance giữ trạng thái chờ sau khi đã trả yêu cầu bổ sung; bản gửi lại phải tương quan với đúng phiếu/lượt đang chờ. Có thể dùng send task “Gửi yêu cầu bổ sung”, sau đó receive task “Nhận bản bổ sung”. Khi nhận, quay lại kiểm tra số tiền trước để xử lý cả trường hợp dữ liệu đã thay đổi.

Nếu dự án chọn kết thúc lượt ngay khi trả bổ sung, lần gửi lại có thể khởi tạo lượt mới có liên kết. Khi ấy không đặt receive task sau end event. Cần chọn một phạm vi nhất quán trước khi thêm boundary timer vào phần chờ.

Để học tác động của timer, dùng giả định mô phỏng tách riêng:

| Giả định mô phỏng | Sự kiện phù hợp để thảo luận | Hành vi cần thể hiện |
|---|---|---|
| Sau 15 phút từ lúc receive task bắt đầu, nhắc một lần nhưng vẫn chờ | Non-interrupting timer boundary | Tạo nhánh gửi nhắc; receive task vẫn chờ |
| Một phương án khác: sau 15 phút thì dừng hoạt động chờ và chuyển xử lý khác | Interrupting timer boundary | Receive task bị ngắt; đi nhánh xử lý được xác nhận |

Hai dòng là hai phương án khác nhau, không phải đồng thời hai quy tắc của bài toán gốc. Mốc 15 phút không phải chỉ tiêu đạt, SLA hay thẩm quyền xử lý thực tế.

Nếu bản bổ sung tới trước 15 phút và hoạt động nhận hoàn tất, timer biên một lần đó không phát một lời nhắc mới sau khi hoạt động đã kết thúc. Nếu timer đã phát nhánh nhắc rồi phản hồi mới tới, cần kiểm tra yêu cầu về nhánh nhắc còn đang chạy thay vì mặc định nó tự bị hủy.

## 7. Ví dụ độc lập: đối soát thông điệp API giao hàng

Tình huống giả lập này không phải luồng chứng từ hoặc hoàn tiền. Sự kiện API giao hàng có thể đến sai thứ tự, được gửi trùng hoặc thất lạc. Đơn vị đối soát được xác định theo **mã vận đơn và mã sự kiện**.

| Lần nhận | Mã vận đơn | Mã sự kiện | Nội dung minh họa | Nhận xét |
|---|---|---|---|---|
| 1 | VD-A | EVT-03 | Đã giao | Nhận trước một số sự kiện trước đó |
| 2 | VD-A | EVT-02 | Đang giao | Đến muộn hơn lần nhận 1 |
| 3 | VD-A | EVT-03 | Đã giao | Gửi lại sự kiện đã nhận |
| 4 | VD-B | EVT-02 | Đang giao | Vận đơn khác; không gộp với VD-A |

Dữ kiện trên chưa cung cấp quy tắc đầy đủ về chuyển trạng thái, độ tin cậy của thời điểm nguồn hoặc thứ tự do nguồn cấp. Vì vậy không tự lấy “bản tin nhận cuối” làm trạng thái mới nhất, cũng không tự kết luận mọi mã có số lớn hơn đều mới hơn. Ký hiệu EVT-02/03 chỉ là mã minh họa.

Các yêu cầu BA cần làm rõ gồm:

- Lưu riêng thời điểm xảy ra tại nguồn nếu có và thời điểm hệ thống nhận; chúng không đồng nghĩa.
- Dùng cặp mã vận đơn + mã sự kiện để xác định bản tin lặp trong tình huống đã cho.
- Nếu cùng cặp khóa có payload khác nhau, ghi nhận bất nhất để đối soát thay vì âm thầm ghi đè.
- Không tạo tác động nghiệp vụ lần hai cho bản tin gửi trùng đã xử lý.
- Không cho trạng thái lùi chỉ vì một bản tin cũ đến sau; cần quy tắc chuyển trạng thái và bằng chứng thứ tự đã được xác nhận.
- Khi nghi thất lạc, ghi nhận tình trạng chưa đủ dữ liệu và xác định cách đối soát với nguồn. Chỉ mô tả thao tác truy vấn hoặc gửi lại nếu hệ thống thực sự có khả năng đó.

Timer có thể đánh dấu một mốc kiểm tra đối soát nếu có yêu cầu thời gian. Timer hết hạn không chứng minh vận đơn đã giao thất bại, cũng không chứng minh một sự kiện cụ thể chắc chắn không tồn tại ở nguồn.

Message catch cũng không tự bảo đảm lưu đệm bản tin đến trước khi instance tới điểm chờ. Nếu cần tiếp nhận bền vững, xử lý đến sớm hoặc đến muộn, phải đặc tả cơ chế tiếp nhận và tương quan trong hệ thống, rồi thể hiện các hành vi nghiệp vụ liên quan trên mô hình.

## 8. Liên kết với đo thời gian chờ và tỷ lệ sai cấp

Sự kiện điều khiển và sự kiện nhật ký có liên hệ nhưng không bắt buộc một-một. Có thể đo tại lúc tác vụ phân công hoàn tất và lúc người nhận bắt đầu, dù không chèn một intermediate event riêng cho mỗi mốc.

### 8.1. Định nghĩa làm việc

Trong bài tập này:

> Thời gian chờ sau phân công = thời điểm người được phân công bắt đầu xử lý − thời điểm phân công.

Nếu có phân công lại, phải chỉ rõ đang đo lần đầu, từng lần hay tới lúc đúng cấp bắt đầu. Không thay thế thời điểm còn thiếu bằng thời điểm một người sai cấp bắt đầu.

> Tỷ lệ sai cấp lần đầu = số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên trong tập quan sát.

Các định nghĩa trên là quy ước đo cho bài tập, chưa phải chỉ tiêu của tổ chức. Cần có mã phiếu/lượt, định danh lần phân công, số tiền đã kiểm tra, tình trạng chứng từ, cấp thực tế và các dấu thời gian phù hợp.

### 8.2. Những trường hợp phải báo riêng

- Phiếu còn thiếu chứng từ và chưa chọn cấp không nằm trong mẫu số sai cấp đã chọn.
- Phiếu chưa xác minh được vì lỗi tra cứu không được tự coi là đủ để đưa vào mẫu số.
- Một lần phân công đã xảy ra sai vẫn là sai theo định nghĩa lần đầu, kể cả được sửa sau đó.
- Phiếu chưa bắt đầu tại lúc chốt có tuổi chờ mở, không có thời gian chờ hoàn tất bằng 0.
- Khoảng chờ bổ sung và khoảng chờ sau phân công là hai khoảng khác nhau; không cộng rồi gọi chung bằng một tên không có định nghĩa.

Không cần thêm timer chỉ để tính các chỉ số này. Timer tạo hành vi khi điều kiện thời gian đạt; việc đo cần dữ liệu và quy ước rõ ràng.

## 9. Bài thực hành

### Đề bài

Sử dụng quy tắc phân luồng ở phần 6. Trong bài tập, giả định việc tiếp nhận là message từ participant người gửi. Phiếu có lỗi tra cứu phải được ghi nhận chưa xác minh và không chọn cấp; đây là giả định bổ sung của bài tập, không phải kết luận thiếu chứng từ.

Các thời điểm cùng ngày, cùng múi giờ. Mỗi dòng là một lượt khác nhau; các dữ kiện về lần phân công đầu tiên được giả định đầy đủ. Mốc chốt là 11:00. Đơn vị số tiền là đồng.

| Lượt | Số tiền | Kết quả kiểm tra/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu tại người nhận lần đầu |
|---|---:|---|---|---|---|
| B01 | 19.000.000 | Tiền hợp lệ, đủ chứng từ | Trưởng bộ phận | 10:00 | 10:10 |
| B02 | 20.000.000 | Tiền hợp lệ, đủ chứng từ | Giám đốc | 10:05 | 10:25 |
| B03 | 0 | Dừng trước kiểm tra chứng từ | Chưa chọn | — | — |
| B04 | 25.000.000 | Tiền hợp lệ, thiếu chứng từ; trả bổ sung | Chưa chọn | — | — |
| B05 | 25.000.000 | Đủ chứng từ; thực tế phân sai, sau đó được chuyển lại | Trưởng bộ phận | 10:15 | 10:30 |
| B06 | 18.000.000 | Đủ chứng từ; xác nhận còn chưa bắt đầu tại 11:00 | Trưởng bộ phận | 10:40 | — |
| B07 | 30.000.000 | Tiền hợp lệ; nguồn tra cứu không hoạt động, chưa xác minh được chứng từ | Chưa chọn | — | — |

Không có thời điểm đúng cấp bắt đầu sau chuyển lại của B05. Dấu “—” không phải giá trị 0.

Thực hiện:

1. Chọn loại sự kiện khởi phát và thông tin cần tương quan cho một lượt gửi.
2. Với B04, giải thích vì sao không bắt buộc dùng error boundary chỉ vì hồ sơ thiếu chứng từ.
3. Với B07, nêu điều kiện để dùng error boundary và thông tin cần ánh xạ nếu nguồn chỉ gửi một message báo lỗi.
4. Một receive task bắt đầu chờ bổ sung lúc 09:00. Với giả định nhắc một lần sau 15 phút nhưng vẫn chờ, chọn loại timer boundary và mô tả trường hợp nhận bổ sung lúc 09:10 và lúc 09:20.
5. Nếu thay bằng interrupting timer, cần thay đổi gì trong cách hiểu hành vi?
6. Tính tỷ lệ sai cấp lần đầu, thời gian chờ của các lượt đã bắt đầu và tuổi chờ mở của B06 theo phần 8.
7. Chỉ ra lỗi của đề xuất “Không tra cứu được chứng từ → mặc định đủ → chọn giám đốc nếu từ 20 triệu”.
8. Trong ví dụ API, giải thích vì sao bản tin VD-A/EVT-03 gửi lại không tạo thêm một sự kiện nghiệp vụ duy nhất và vì sao VD-B/EVT-02 không được gộp với VD-A/EVT-02.

### Gợi ý tự đối chiếu

**Khởi phát và tương quan.** Message start phù hợp với giả định participant người gửi gửi một lượt phiếu. Cần định danh phiếu, lượt gửi và thông điệp theo hợp đồng dữ liệu; nếu có yêu cầu tra cứu, cần định danh lần yêu cầu để không gắn phản hồi cũ vào lần mới. Message flow nối participant, sequence flow tiếp tục trong process bên xử lý.

**Thiếu chứng từ.** B04 là kết quả nghiệp vụ dự kiến: kiểm tra tiền hợp lệ, kiểm tra thấy thiếu, trả bổ sung trước chọn cấp. Có thể dùng gateway và nhánh xử lý. Không có căn cứ tự biến nó thành sự cố kỹ thuật hoặc tự thêm thời hạn xử lý.

**Không tra cứu được.** B07 khác với B04 vì chưa biết chứng từ đủ hay thiếu. Error boundary chỉ phù hợp nếu hoạt động hoặc subprocess được gắn có thể phát BPMN error theo thiết kế. Nếu nhận một message báo lỗi, cần mô tả nhận message và cách diễn giải/ánh xạ; không giả định error boundary tự bắt mọi phản hồi lỗi bên ngoài. Nhánh sự cố phải giữ trạng thái chưa xác minh và chưa chọn cấp.

**Timer không ngắt.** Với giả định nhắc sau 15 phút nhưng vẫn chờ, dùng non-interrupting timer boundary trên hoạt động nhận phù hợp. Nếu nhận bổ sung lúc 09:10 và hoạt động nhận hoàn tất, timer không phát nhánh nhắc mới lúc 09:15. Nếu đến 09:15 vẫn chờ, timer có thể tạo nhánh nhắc; tới 09:20 nhận bổ sung thì hoạt động nhận đi tiếp. Không tự suy ra nhánh nhắc đã khởi phát sẽ bị hủy ngay.

**Timer ngắt.** Nếu dùng interrupting timer, tới 09:15 hoạt động nhận bị ngắt và luồng đi theo nhánh khác. Phản hồi lúc 09:20 là phản hồi đến sau khi hoạt động chờ ban đầu đã dừng; cần yêu cầu xử lý đến muộn. Không thể vẫn mô tả như hoạt động nhận cũ đang chờ bình thường.

**Tỷ lệ sai cấp.** B01, B02, B05 và B06 hợp lệ, đủ chứng từ và có phân công đầu tiên. B05 sai; ba lượt còn lại đúng. Tỷ lệ là 1/4 = 25%. B03, B04, B07 không thuộc mẫu số đã định nghĩa. Việc B05 được chuyển lại không xóa sai ở lần đầu.

**Thời gian chờ.** B01 là 10 phút, B02 là 20 phút, B05 là 15 phút tại người nhận lần đầu. Trung bình ba lần đã bắt đầu là (10 + 20 + 15)/3 = 15 phút. B06 còn chờ, có tuổi chờ mở từ 10:40 đến 11:00 là 20 phút, phải báo riêng. Chưa tính được thời gian B05 chờ tới khi đúng cấp bắt đầu vì thiếu mốc đó.

**Mặc định đủ.** Đề xuất ở câu 7 biến việc không có kết quả kiểm tra thành một kết quả đủ chứng từ. Nó cho phép chọn cấp khi chưa chứng minh đủ điều kiện, sai ý nghĩa dữ liệu và bỏ qua thứ tự kiểm tra. Cần tách kết quả đủ, thiếu và chưa xác minh, cùng hành vi có căn cứ cho từng trường hợp.

**Khóa sự kiện giao hàng.** Trong tình huống đã cho, cặp mã vận đơn + mã sự kiện là đơn vị đối soát. Hai lần nhận VD-A/EVT-03 với cùng nội dung là một sự kiện duy nhất được gửi lại, nhưng có thể lưu hai lần nhận phục vụ vận hành. VD-B/EVT-02 thuộc vận đơn khác nên không trùng với VD-A/EVT-02. Việc chọn trạng thái hiện tại còn cần quy tắc thứ tự và chuyển trạng thái đã xác nhận.

## 10. Những câu hỏi cần chốt trước khi đưa mô hình cho phát triển

| Chủ đề | Câu hỏi cần có câu trả lời |
|---|---|
| Message | Ai gửi/nhận, payload gì, khóa tương quan nào, thông điệp khởi tạo hay tiếp tục instance? |
| Gửi lặp | Nhận diện trùng theo định danh nào, giữ dấu xử lý ở đâu, cùng khóa khác nội dung xử lý thế nào? |
| Đến sớm/đến muộn | Thông điệp được tiếp nhận ra sao khi chưa hoặc không còn có điểm chờ phù hợp? |
| Timer | Mốc tính nào, múi giờ/lịch nào, một lần hay chu kỳ, dừng trong điều kiện nào? |
| Boundary | Gắn vào hoạt động nào, chỉ có hiệu lực khi nào, ngắt hay tiếp tục hoạt động? |
| Error | Hoạt động nào phát BPMN error, mã nào được bắt, phản hồi ngoài hệ thống được ánh xạ ra sao? |
| Phục hồi | Có thử lại không, thử lại an toàn không, có nguy cơ tác động trùng hoặc kết quả chưa biết không? |
| Nghiệp vụ | Nhánh lỗi có giữ được điều kiện tiền và chứng từ trước khi chọn cấp không? |
| Đo lường | Mã liên kết, dấu thời gian, mẫu số và trường hợp còn chờ đã được định nghĩa chưa? |

Message làm rõ việc trao đổi, timer làm rõ tác động của thời gian, error làm rõ cơ chế lỗi và boundary làm rõ phản ứng trong lúc hoạt động còn chạy. Mỗi phần tử cần đi cùng điều kiện kích hoạt, phạm vi và kết quả kiểm chứng được để mô hình trở thành căn cứ đặc tả và nghiệm thu.