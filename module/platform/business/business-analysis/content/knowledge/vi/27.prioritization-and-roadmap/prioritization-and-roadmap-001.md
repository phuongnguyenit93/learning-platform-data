# Xác định tiêu chí ưu tiên dựa trên giá trị, rủi ro và cấp thiết

Khi nhiều yêu cầu cùng được gọi là “quan trọng” hoặc “cần làm ngay”, một danh sách ưu tiên dễ phản ánh tiếng nói mạnh nhất thay vì kết quả cần đạt. Ngược lại, một bảng điểm trông chính xác có thể đặt việc thuận tiện lên trước một điều kiện bắt buộc nếu nhóm cộng mọi tiêu chí theo cùng một cách.

Trong Business Analysis, xác định tiêu chí ưu tiên là làm rõ cơ sở lựa chọn: việc nào bảo vệ hoặc tạo giá trị gì, rủi ro nào liên quan, vì sao thời điểm có ý nghĩa và cần bằng chứng nào. Tiêu chí giúp giải thích thứ tự, nhưng không tự tạo lịch cam kết, thẩm quyền phê duyệt hoặc quyền bỏ qua quy tắc.

Bài sử dụng quy trình duyệt phiếu giả lập làm ví dụ chính. Các mã hạng mục, thang mô tả, cấu trúc hồ sơ và dữ liệu thực hành bổ sung là thiết kế học tập. Không có SLA, hạn giao bắt buộc, danh sách chứng từ, ngân sách hay cơ cấu trách nhiệm chi tiết được cung cấp; không tự thêm những yếu tố đó để làm một hạng mục có vẻ cấp thiết hơn.

## 1. Chốt đang ưu tiên điều gì và cho quyết định nào

Trước khi chọn tiêu chí, cần xác định đối tượng:

| Đối tượng | Câu hỏi ưu tiên |
|---|---|
| Vấn đề hoặc nhu cầu | Cần tập trung tìm hiểu và xử lý kết quả nào trước? |
| Phương án | Cách giải quyết nào đáng được kiểm chứng hoặc thực hiện tiếp? |
| Hạng mục thay đổi | Phần việc nào nên nhận năng lực thực hiện trước? |
| Hoạt động học hỏi | Câu hỏi nào cần được trả lời để tránh quyết định sai? |
| Hồ sơ vận hành | Trường hợp nào cần tiếp nhận và xử lý theo cơ chế đã xác nhận? |

Không chấm một vấn đề rộng như “giảm sai cấp” cạnh một công việc nhỏ như “đổi nhãn nút” rồi coi hai điểm cùng đơn vị. Một bên là kết quả, một bên là cách làm cụ thể; cần tách cấp độ hoặc mô tả chúng thành những hạng mục so được.

Cũng cần chỉ rõ bước quyết định: chọn việc để khảo sát, chọn phạm vi thử hay sắp thứ tự thực hiện. Một hạng mục đáng khảo sát trước chưa có nghĩa đã được chọn triển khai.

### Mẫu phát biểu một hạng mục

```text
Vấn đề hoặc cơ hội:
Kết quả mong muốn:
Nhóm người/quy trình chịu tác động:
Phạm vi và điểm chưa biết:
Cơ chế thay đổi dự kiến:
Bằng chứng hiện có:
Điều kiện bắt buộc:
Phụ thuộc:
Câu hỏi cần quyết định:
```

“Làm bảng theo dõi đẹp hơn” chưa đủ rõ. Có thể viết lại thành “giúp người theo dõi phân biệt khoảng chờ đã hoàn tất, đang mở và chưa xác minh để không báo thời gian chờ thấp giả”. Khi đó mới biết giá trị liên quan đến điều gì.

Không mặc định giải pháp được đề nghị là cách duy nhất. Nếu nhu cầu là giảm công việc giao sai, có thể phải khảo sát mô hình, ánh xạ hoặc dữ liệu, thay vì chỉ sửa một màn hình.

## 2. Giữ quy tắc bắt buộc tách khỏi các tiêu chí đánh đổi

Quy tắc của tình huống:

| Mã | Quy tắc đã xác nhận |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng |
| R4 | Với phiếu hợp lệ và đủ chứng từ, giám đốc duyệt từ 20.000.000 đồng |

Cần đo thời gian chờ và tỷ lệ sai cấp. Đây là cơ sở nghiệp vụ, không phải tập ý kiến có thể đổi tùy theo tổng điểm.

Hai loại quyết định phải được phân biệt:

1. **Độ phù hợp của kết quả:** phương án hoặc phiên bản được đưa vào sử dụng có đáp ứng R1–R4 và phạm vi đo đã thống nhất không?
2. **Thứ tự làm việc:** trong những công việc cần thiết, cần khảo sát, sửa, kiểm thử hoặc phối hợp theo thứ tự nào?

Có thể sửa từng phần theo trình tự, nhưng không gọi một phiên bản chưa đáp ứng điều kiện bắt buộc là đã hoàn thành toàn bộ yêu cầu. Ví dụ, sửa ngưỡng 20 triệu mà vẫn chọn cấp cho tiền có phần lẻ chưa chứng minh quy trình đúng.

Một hạng mục ít công sức hoặc được nhiều người thích không bù cho việc chọn sai cấp. Ngược lại, “bắt buộc” không tự xác định mọi hoạt động phải bắt đầu cùng lúc hoặc một hạn giao cụ thể. Cần căn cứ rủi ro, phụ thuộc và năng lực để tổ chức thực hiện.

### Phạm vi phát hành khác với thứ tự sửa

Một nhóm sửa có thể gồm:

```text
Kiểm tra số nguyên dương
    + xử lý thiếu chứng từ trước chọn cấp
    + áp dụng ngưỡng 20 triệu đúng
    + ánh xạ đúng sang công việc thực tế
    + kiểm chứng toàn luồng.
```

Có thể làm các phần theo thứ tự kỹ thuật phù hợp. Nhưng trước khi coi phạm vi đó đáp ứng nghĩa vụ, cần bằng chứng cho toàn bộ nhóm. Không dùng một điểm ưu tiên cao để miễn các ca còn chưa đạt.

Nếu cần một biện pháp tạm thời cho hiện trạng đang có lỗi, cơ chế, quyền thực hiện và giới hạn cần được xác nhận trong dự án. Bài không tự đặt cấp duyệt tạm, quyền bỏ bước hoặc SLA.

## 3. Giá trị: kết quả có ích nào sẽ thay đổi?

Giá trị không chỉ là tiền, số tính năng hoặc số người yêu cầu. Có thể đến từ bảo vệ độ đúng, bớt làm lại, có dữ liệu để quyết định hoặc giúp một nhóm hoàn thành nhiệm vụ.

| Khía cạnh giá trị | Câu hỏi cần hỏi | Bằng chứng có thể cần |
|---|---|---|
| Độ đúng | Hạng mục bảo vệ hoặc cải thiện kết quả nghiệp vụ nào? | Quy tắc, sai lệch đã xác minh và ca đối chiếu |
| Công sức | Ai đang làm thao tác hoặc làm lại, và cơ chế nào giúp giảm? | Quan sát nhiệm vụ, số lượt và thời gian thao tác |
| Khả năng xử lý | Người sử dụng có thể tiếp tục công việc đang bị chặn không? | Hồ sơ vướng mắc và điểm phụ thuộc |
| Khả năng quan sát | Có làm rõ đầu ra, nguyên nhân hoặc dữ liệu chưa biết không? | Bằng chứng cần có và cách sử dụng sau khi thu |
| Trải nghiệm | Nhiệm vụ nào dễ hoàn tất đúng hơn? | Thử nhiệm vụ, lỗi thao tác và nhu cầu trợ giúp |
| Giá trị tiền | Khoản thu tăng hoặc chi có thể tránh nào có căn cứ? | Cơ sở quy đổi, phạm vi và thời điểm |

Không biến một lợi ích chung như “tăng hiệu quả” thành mức cao nhất mà không mô tả cơ chế. Một cách viết có thể kiểm tra:

```text
Thay đổi
  -> cách xử lý khác đi
  -> kết quả quan sát được
  -> người/nhóm nhận lợi ích
  -> điều kiện để lợi ích xuất hiện.
```

Ví dụ: giữ cấp giao lần đầu sau khi sửa → báo cáo vẫn thấy lần giao sai → người theo dõi xác định đúng chất lượng ban đầu → có thể tìm và xử lý nguyên nhân. Giá trị trực tiếp là thông tin đúng; chưa có dữ liệu để tự quy thành số tiền tiết kiệm.

### Giữ phạm vi của lợi ích

Một thay đổi chỉ tác động màn hình nhập không tự giảm lỗi từ một kênh khác. Một thay đổi làm mô hình chạy nhanh chưa chứng minh người nhận bắt đầu sớm hơn sau giao việc.

Nếu giảm công sức nhóm này nhưng thêm việc nhóm khác, cần trình bày cả hai. Không chấm “giá trị cao” chỉ dựa vào phần thuận lợi hoặc đếm cùng một chuỗi lợi ích ở nhiều tiêu chí để tăng điểm.


## 4. Rủi ro: điều gì xảy ra nếu làm, chưa làm hoặc làm sai?

Không dùng một nhãn “rủi ro cao” cho nhiều câu hỏi khác nhau:

| Loại xem xét | Câu hỏi | Ví dụ giả lập |
|---|---|---|
| Rủi ro khi trì hoãn | Nếu chưa xử lý, kết quả nào tiếp tục có thể bị ảnh hưởng? | Luồng đang có lỗi tiếp tục giao sai cấp ở đúng ngưỡng |
| Rủi ro của thay đổi | Khi sửa, có thể gây tác động mới nào? | Bộ ánh xạ đổi khiến các cấp khác bị giao sai |
| Rủi ro do chưa biết | Thiếu bằng chứng nào có thể làm sai lựa chọn? | Chưa biết kết quả cuối có che việc chọn cấp trước trả lại không |

Rủi ro khi trì hoãn có thể làm hạng mục cần được xem xét sớm hơn. Rủi ro của thay đổi không tự có nghĩa nên làm muộn: có thể cần thử giới hạn, chia phần hoặc xác minh sớm để giảm điều chưa biết.

Một vấn đề đã quan sát khác với rủi ro. Nếu đã xác minh phiếu 20 triệu bị giao trưởng bộ phận, ghi lỗi hiện có. Rủi ro liên quan là lỗi có thể tiếp tục ảnh hưởng các lượt khác nếu chưa khắc phục.

### Viết thành kịch bản có đối tượng

```text
Trong điều kiện nào,
sự kiện nào có thể xảy ra hoặc vấn đề nào tiếp tục tồn tại,
ảnh hưởng kết quả/người nào,
trên phạm vi nào,
và hiện có bằng chứng gì?
```

“Có thể sai nghiệp vụ” chưa cho biết gì cần bảo vệ. Có thể viết:

> Nếu bước chọn cấp chạy trước điều kiện chứng từ, phiếu thiếu chứng từ có thể tạo công việc duyệt rồi mới trả lại. Cần kiểm tra thứ tự và tác động thực tế, không chỉ phản hồi cuối.

Nếu có bằng chứng đã xảy ra, nêu mã ca, dữ liệu, phiên bản và giới hạn. Nếu chưa có, giữ nhãn giả thuyết/rủi ro, không chuyển thành lỗi xác nhận để đẩy ưu tiên lên.

### Không tự gán xác suất

Mười ca thử đều đúng không tự chứng minh xác suất đúng 100% trong vận hành. Một mẫu chọn riêng ca lỗi cũng không đại diện toàn bộ phiếu.

Nếu chưa có dữ liệu ước lượng khả năng xảy ra, ghi rõ giới hạn. Có thể mô tả mức ảnh hưởng, phạm vi đã biết và điều cần kiểm chứng, thay vì đặt một xác suất tùy ý.

Không nhân các mức thứ bậc như 1–3 rồi trình bày kết quả như tiền tổn thất hoặc xác suất. Nếu dùng thang, cần ý nghĩa và cách sử dụng được thống nhất.

### Phần rủi ro được giảm phải cụ thể

“Làm thêm nhật ký” có thể giảm khó khăn xác minh, nhưng không tự ngăn giao sai cấp. “Sửa điều kiện” có thể giảm một lỗi quyết định, nhưng chưa chứng minh công việc đã tạo trước đó được khắc phục.

Đánh giá hạng mục theo đúng tác động của nó: phòng ngừa, phát hiện, hỗ trợ xử lý hay khắc phục. Những vai trò này có giá trị khác nhau và có thể cần kết hợp.

## 5. Cấp thiết: vì sao thời điểm làm thay đổi kết quả?

Cấp thiết là mối quan hệ giữa việc chậm xử lý và hệ quả. Một lời yêu cầu mạnh không tự tạo hạn bắt buộc; một hạng mục được đề nghị từ lâu cũng không tự cần làm trước.

Có thể tìm căn cứ:

| Căn cứ về thời điểm | Cần xác minh |
|---|---|
| Vấn đề tiếp tục phát sinh | Đang có luồng hoạt động nào, loại ảnh hưởng và phạm vi nào? |
| Mốc phụ thuộc | Hạng mục nào phải có kết quả trước khi việc khác được quyết định hoặc thực hiện? |
| Cửa sổ thực hiện | Có thời điểm phối hợp hoặc điều kiện thực hiện thực sự bị giới hạn không? |
| Hạn đã được xác nhận | Nguồn, phạm vi, hậu quả và người có trách nhiệm xác nhận |
| Giá trị suy giảm theo chậm trễ | Cơ chế suy giảm và dữ liệu hỗ trợ là gì? |
| Thông tin cần biết trước cam kết | Nếu không kiểm chứng bây giờ, quyết định nào có thể sai hoặc phải làm lại? |

Bài không cung cấp hạn giao, SLA, cửa sổ triển khai hoặc yêu cầu pháp lý. Không tự viết “phải xong trong 24 giờ” hoặc “trước cuối quý” để tạo điểm cấp thiết.

Có thể nói cần xem xét sớm một lỗi đang tồn tại vì nghĩa vụ bị vi phạm; vẫn cần làm rõ phạm vi hoạt động hiện tại và quyền xử lý. Không biến khuyến nghị “ưu tiên xác minh/khắc phục” thành một cam kết ngày hoàn thành chưa có căn cứ.

### Phân biệt cấp thiết và độ tuổi yêu cầu

Yêu cầu chờ lâu có thể cho thấy vấn đề cần xem xét, nhưng không thay thế căn cứ về giá trị và hệ quả chậm trễ. Ưu tiên chỉ theo ngày gửi có thể để một sai lệch mới nghiêm trọng nằm sau một cải tiến hình thức cũ.

Ngược lại, không liên tục bỏ qua nhu cầu chưa có người thúc giục. Cần thu tác động và bằng chứng để nó được xét theo cùng tiêu chí.

### Tránh tính cùng tác động hai lần

Nếu tiêu chí rủi ro đã mô tả ảnh hưởng của việc trì hoãn, tiêu chí cấp thiết cần tập trung phần thời điểm, chẳng hạn một mốc phụ thuộc đã xác nhận. Không ghi cùng câu “có thể giao sai cấp” vào cả hai rồi nhân đôi ảnh hưởng chỉ vì có hai cột.

Có thể dùng cùng một bằng chứng cho nhiều câu hỏi, nhưng phải chỉ rõ khía cạnh khác nhau. Nếu không tách được nghĩa, gộp hoặc sửa tiêu chí.

## 6. Viết thang mô tả trước khi đánh giá

Một từ điển tiêu chí có thể giữ:

```text
Mã và tên:
Câu hỏi:
Liên kết mục tiêu/quy tắc:
Đối tượng và phạm vi:
Biểu hiện hoặc số đo:
Mức mô tả và cách diễn giải:
Nguồn bằng chứng:
Cách xử lý chưa biết:
Điểm có thể trùng với tiêu chí khác:
Trách nhiệm xác nhận trong dự án:
```

Dưới đây là **thang minh họa**, chưa phải thang đã được tổ chức phê duyệt. Nó cho thấy cần mô tả nội dung thay vì chỉ dùng từ thấp/vừa/cao.

| Tiêu chí | Biểu hiện mức thấp trong phạm vi so sánh | Biểu hiện mức giữa | Biểu hiện mức cao | Khi chưa biết |
|---|---|---|---|---|
| Giá trị trực tiếp | Cải thiện một thao tác phụ, chưa thấy liên kết rõ với kết quả chính | Cải thiện nhiệm vụ đã xác định cho một nhóm/phạm vi | Bảo vệ hoặc cải thiện trực tiếp kết quả cốt lõi đã xác nhận | Ghi giả thuyết và cách kiểm chứng, chưa gán mức tốt |
| Rủi ro khi chưa xử lý | Tác động đã biết hạn chế trong phạm vi | Có ảnh hưởng đáng xem xét cần mô tả rõ | Có sai lệch/rủi ro tác động trực tiếp đến nghĩa vụ trọng yếu và bằng chứng cụ thể | Ghi chưa đủ căn cứ về ảnh hưởng hoặc phạm vi |
| Cấp thiết | Chưa có bằng chứng mốc gần hay hệ quả tăng theo chậm trễ trong phạm vi đã khảo sát | Có mốc hoặc hệ quả theo thời gian cần phối hợp | Có mốc/hệ quả theo thời gian được xác nhận làm bước tiếp không thể chờ theo cơ chế dự án | Ghi thiếu căn cứ, không tự coi bằng mức thấp |

Các từ “hạn chế”, “đáng xem xét” và “trọng yếu” phải được cụ thể hóa theo phạm vi thực tế trước khi chấm. Bảng không tự tạo một mức thiệt hại hoặc thời hạn. Nếu chưa có cách hiểu chung, giữ nhận xét có căn cứ thay vì vội tạo tổng điểm.

Một tiêu chí về rủi ro của thay đổi nên ghi riêng: cách thử, mức chưa biết, khả năng chia phần và phụ thuộc. Không dùng mức cao của rủi ro thay đổi cùng chiều với rủi ro trì hoãn mà không giải thích, vì chúng có vai trò khác trong quyết định.

### Nếu dùng điểm số

Có thể ánh xạ các mức vào điểm sau khi được thống nhất, nhưng giữ mô tả và bằng chứng gốc. Phải biết điểm càng cao là càng cần ưu tiên hay càng bất lợi trước khi cộng.

Trọng số là lựa chọn về mức đánh đổi, không phải sự thật tự có. Cần lý do và trách nhiệm xác nhận; không sửa trọng số sau khi thấy kết quả chỉ để một hạng mục thắng.

Không dùng 0 thay cho thiếu dữ liệu. Không cộng mọi cột nếu có điều kiện bắt buộc, thang không cùng ý nghĩa hoặc khoảng trống có thể đảo thứ tự.

Một tổng bằng nhau chưa nói hai hạng mục có cùng tác động. Có thể cần xem hồ sơ tiêu chí, phụ thuộc hoặc thu thêm bằng chứng, thay vì thêm chữ số để phá hòa.


## 7. Đưa phụ thuộc và công sức vào bước sắp thứ tự

Giá trị, rủi ro và cấp thiết giúp giải thích cần ưu tiên kết quả nào. Để chọn thứ tự thực hiện, còn cần biết phụ thuộc, công sức và năng lực sẵn có.

| Yếu tố | Vai trò |
|---|---|
| Phụ thuộc dữ liệu | Có cần nguồn trạng thái chứng từ hoặc lịch sử trước khi tính kết quả không? |
| Phụ thuộc quyết định | Có câu hỏi quy tắc hoặc quyền thực hiện cần được chốt trước không? |
| Phụ thuộc triển khai | Thành phần, môi trường, tích hợp hoặc công việc khác cần có trước |
| Công sức | Cần làm và kiểm chứng bao nhiêu, dựa trên cơ sở nào? |
| Năng lực thực hiện | Vai trò nào có thể làm, có thời gian và trách nhiệm được xác nhận chưa? |
| Phần việc có thể tách | Có tạo một kết quả hoàn chỉnh có ích, không vi phạm nghĩa vụ còn lại không? |

Một việc lớn có thể cần chia để học sớm, nhưng không cắt bỏ điều kiện bắt buộc. Một việc nhỏ có thể làm sớm nếu không cản những kết quả cần bảo vệ, nhưng “dễ làm” chưa đủ để đẩy nó lên trước lỗi có căn cứ.

Không lấy công sức chưa biết làm 0 hoặc dùng một số ước lượng thô như cam kết lịch. Ưu tiên không tự trả lời làm trong bao lâu.

### Thứ tự kiểm tra nghiệp vụ không tự là thứ tự phát triển

R1 yêu cầu kiểm tra tiền trước xử lý chứng từ và phân cấp trong một lần xử lý phiếu. Nó không tự buộc nhóm phát triển phải sửa mã kiểm tra tiền trước khi đọc hoặc thiết kế phần chứng từ.

Có thể cần khảo sát cả luồng trước để hiểu lỗi. Nhóm có thể sửa các phần theo cách phù hợp với kiến trúc, miễn kết quả đưa vào sử dụng được kiểm chứng đúng thứ tự nghiệp vụ.

Không nhầm hai loại thứ tự để tạo một kế hoạch thiếu căn cứ hoặc bỏ thử tích hợp.

### Ưu tiên công việc thu bằng chứng

Một hạng mục có thể tạo giá trị bằng cách giảm điều chưa biết trước một quyết định lớn. Ví dụ, đối soát đầu ra mô hình với công việc thực tế giúp phân biệt lỗi quy tắc với lỗi ánh xạ, nhờ đó tránh sửa nhầm thành phần.

Cần nêu câu hỏi sẽ được trả lời và quyết định nào phụ thuộc. “Khảo sát thêm” chung chung không nên tồn tại như một hạng mục không có điểm kết thúc.

Kết quả học hỏi có thể là không tiếp tục một phương án. Điều đó vẫn có ích nếu giúp tránh cam kết sai; không đánh giá một phép thử chỉ theo việc nó có củng cố đề xuất ban đầu hay không.

## 8. Tổ chức cuộc trao đổi ưu tiên có bằng chứng

Một trình tự có thể dùng:

1. **Thống nhất phạm vi và đối tượng:** đang ưu tiên việc để tìm hiểu, sửa hay đưa vào sử dụng.
2. **Tách nghĩa vụ bắt buộc:** chỉ rõ những điều không thể bù bằng tổng điểm.
3. **Viết tiêu chí và cách hiểu:** giá trị, rủi ro khi trì hoãn, cấp thiết; ghi riêng rủi ro thay đổi.
4. **Thu bằng chứng:** dữ kiện, phiên bản, phạm vi quan sát và điều còn thiếu.
5. **Xem từng hạng mục:** giữ khác biệt giữa quan sát, suy luận và ưu tiên của một nhóm.
6. **Kiểm tra phụ thuộc và công sức:** xác định việc mở đường, nhóm cần phối hợp và phần chưa thể ước lượng.
7. **Ghi thứ tự hoặc bước tiếp:** giải thích bằng tiêu chí, nêu điều kiện và trách nhiệm cần chốt.
8. **Đặt cách xem xét lại:** bằng chứng, phạm vi hoặc điều kiện nào đổi thì cần đánh giá lại.

Không ghi biên bản là “mọi người đã đồng ý triển khai” nếu nhóm chỉ đồng ý thử thêm. Không dùng sự im lặng làm căn cứ đồng thuận.

### Phân biệt các loại ý kiến khác nhau

- Tranh luận phiếu 20 triệu thuộc cấp nào: đối chiếu R4 đã xác nhận.
- Tranh luận đã tạo công việc trước khi trả lại chưa: đối soát dữ kiện, không biểu quyết.
- Tranh luận nên cải thiện thao tác hay khả năng truy nguyên trước, khi đều đạt nghĩa vụ: trình bày đánh đổi và dùng cơ chế quyết định được xác nhận.
- Tranh luận một hạng mục có hạn bắt buộc: làm rõ nguồn và hậu quả; không chỉ gắn nhãn cấp thiết.

Người ra quyết định cần có thẩm quyền phù hợp với phạm vi, nhưng bài không tự chỉ định ai. BA có thể tạo cấu trúc và liên kết bằng chứng, không vì thế có quyền thay ngưỡng duyệt hoặc chấp nhận sai nghĩa vụ.

### Khi dữ liệu chưa đủ

Có thể phân loại:

| Nhóm | Bước tiếp có thể đề nghị |
|---|---|
| Sai lệch đã xác nhận | Xác định phạm vi tác động, trách nhiệm xử lý và phần khắc phục/kiểm chứng |
| Cần thiết nhưng thiếu khả thi | Thử kỹ thuật, đối soát hoặc làm rõ phụ thuộc trước khi cam kết |
| Lợi ích còn là giả thuyết | Thử nhiệm vụ hoặc thu dữ liệu để kiểm tra chuỗi giá trị |
| Chưa có căn cứ cấp thiết | Làm rõ thời điểm; không tự tạo hạn để đưa lên đầu |
| Cải tiến có thể đánh đổi | So theo cùng tiêu chí và năng lực sau khi giữ các nghĩa vụ cần thiết |

Nhóm này là cách tổ chức trao đổi, không phải chính sách phân loại đã được tổ chức phê duyệt.

## 9. Đo kết quả đúng để không ưu tiên theo số liệu sai

Hai chỉ số trong bài có thể giúp xác định vấn đề cần xem xét, nhưng không thay toàn bộ tiêu chí.

### Tỷ lệ sai cấp lần đầu

Định nghĩa học tập:

```text
Mẫu số:
  Phiếu có tiền nguyên dương, đủ chứng từ,
  và cấp thực tế giao lần đầu đã xác minh.

Tử số:
  Phiếu trong mẫu số được giao cấp đầu
  khác cấp theo R3/R4.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Giữ cấp đầu dù sau đó sửa. Nếu chỉ nhìn cấp hiện tại, vấn đề có thể biến mất khỏi báo cáo và bị hạ ưu tiên sai.

Báo riêng phiếu đủ điều kiện nhưng chưa xác minh được cấp, và những phiếu tiền sai/thiếu chứng từ nhưng đã bị phân cấp. Các nhóm sau không thuộc mẫu số trên nhưng vẫn là vi phạm cần xử lý.

Nếu mẫu số bằng 0, báo chưa tính được theo tập quan sát, không ghi 0% như bằng chứng không có lỗi. Không lấy tỷ lệ ở mẫu chọn riêng ca đáng nghi để đại diện toàn bộ luồng.

### Thời gian chờ

Định nghĩa học tập:

```text
Khoảng chờ đã hoàn tất của lần giao đầu
  = lúc người nhận lần đầu bắt đầu xử lý
    - lúc giao lần đầu.
```

Báo riêng:

- Khoảng chờ có đủ hai mốc.
- Tuổi chờ đang mở của phiếu xác nhận chưa bắt đầu tại mốc chốt.
- Phiếu mốc hoặc trạng thái bắt đầu chưa xác minh.
- Dữ liệu thời gian mâu thuẫn cần đối soát.

Không gán dữ liệu thiếu bằng 0. Thiếu mốc bắt đầu chưa chứng minh phiếu vẫn chờ. Không lấy mốc chốt làm mốc bắt đầu để trộn hồ sơ mở vào trung bình hoàn tất.

Khoảng chờ ở người nhận sai cấp khác thời gian đến người có đúng thẩm quyền bắt đầu sau sửa. Muốn đo chỉ số sau cần thêm mốc. Không có SLA thì số phút không tự chứng minh vi phạm SLA hoặc tạo một hạn xử lý.

### Dữ liệu tốt hơn có thể làm số báo cáo xấu hơn

Khi bắt đầu giữ cấp đầu hoặc xác minh nguồn, có thể phát hiện nhiều sai lệch hơn. Điều đó chưa chứng minh thay đổi làm chất lượng kém đi; có thể phạm vi quan sát đã đầy đủ hơn.

Tương tự, nếu chỉ những hồ sơ nhanh hoàn tất được tính trung bình, con số có thể thấp trong khi hồ sơ lâu vẫn mở. Ưu tiên chỉ từ trung bình đó dễ bỏ sót điểm nghẽn.

Mỗi nhận xét cần ghi tập dữ liệu, độ đầy đủ, phiên bản và giới hạn. Không lấy biến động một chỉ số làm nguyên nhân đã được chứng minh mà bỏ qua thay đổi loại phiếu hoặc kênh.


## 10. Thực hành: ưu tiên khi có lỗi đã biết và nhiều yêu cầu cải tiến

### 10.1. Bối cảnh và dữ liệu giả lập

Để luyện quyết định, giả định quy trình trong tình huống vẫn nhận phiếu trong thời gian xem xét. Chưa có số lượng nhận theo kỳ, lịch triển khai, công sức ước lượng hoặc người có quyền quyết định được chỉ định. Đây là bối cảnh học tập, không mô tả hoạt động của một tổ chức thật.

Tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt 10:00. Các lượt độc lập.

| Phiếu | Tiền, đồng | Chứng từ | Hành vi lần đầu | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| F01 | 19.000.000 | Đủ | Giao trưởng bộ phận | 09:00 | 09:10 |
| F02 | 20.000.000 | Đủ | Giao trưởng bộ phận; sau đó sửa sang giám đốc | 09:05 | 09:25 |
| F03 | 25.000.000 | Đủ | Giao giám đốc | 09:10 | 09:40 |
| F04 | 18.000.000 | Đủ | Giao trưởng bộ phận; xác nhận chưa bắt đầu tại 10:00 | 09:20 | Chưa bắt đầu |
| F05 | 19.000.000 | Đủ | Giao trưởng bộ phận; nguồn bắt đầu chưa xác minh | 09:30 | Chưa biết |
| F06 | 0 | Thiếu | Kiểm tra chứng từ trước, trả lại bổ sung; chưa chọn cấp | — | — |
| F07 | 25.000.000 | Thiếu | Chọn giám đốc và tạo công việc, sau đó mới trả lại bổ sung | — | — |
| F08 | 20.000.000,5 | Đủ | Chọn giám đốc và tạo công việc | — | — |

Bằng chứng và giới hạn:

- Số tiền, trạng thái chứng từ, cấp đầu và các hành vi được mô tả đã xác minh trong tình huống giả lập.
- F01–F05 có dấu vết kiểm tra tiền, chứng từ trước chọn cấp. Sai ngưỡng F02 là vấn đề đã xác nhận.
- F07 đã thực sự tạo công việc trước khi trả lại, không chỉ hiện một nhãn tạm.
- Chưa có mốc người nhận đúng cấp bắt đầu sau sửa F02 hoặc mốc phê duyệt cuối.
- Cấp đầu F05 đã được xác minh, dù nguồn bắt đầu còn chưa rõ.
- Dấu gạch ở F06–F08 không phải khoảng chờ bằng 0.
- Không có SLA, chỉ tiêu thời gian, hạn giao, tiền thiệt hại hoặc công sức lao động.
- Tập quan sát không có kế hoạch lấy mẫu đủ để suy rộng tỷ lệ ra toàn bộ vận hành.

### 10.2. Các hạng mục được đề nghị

| Mã | Hạng mục giả lập | Bằng chứng hoặc điểm còn thiếu |
|---|---|---|
| J01 | Bảo đảm kiểm tra số nguyên dương và xử lý trước các bước tiếp theo | F06 và F08 cho thấy điều kiện/thứ tự chưa đúng; chưa xác định thành phần cần sửa |
| J02 | Bảo đảm thiếu chứng từ được trả trước chọn cấp/tạo công việc | F07 cho thấy vi phạm; cần xem cả tác động đã tạo |
| J03 | Sửa áp dụng ngưỡng và ánh xạ cấp tại 20 triệu | F02 sai cấp đầu; cần xác minh nguyên nhân ở quy tắc, ánh xạ hay dữ liệu |
| J04 | Giữ lịch sử và đối soát nguồn để đo sai cấp/chờ đúng định nghĩa | Có bằng chứng cấp đầu ở bộ mẫu; mốc bắt đầu F05 chưa rõ; chưa khảo sát độ đầy đủ toàn bộ nguồn |
| J05 | Thêm hướng dẫn nhập liệu và nội dung phản hồi cho người gửi | Chưa có quan sát nhiệm vụ để biết người gửi vướng gì; không tự sửa được định tuyến phía sau |
| J06 | Đổi bố cục/màu trình bày trên bảng theo dõi | Chưa có bằng chứng lỗi hoàn thành nhiệm vụ hoặc vấn đề tiếp cận liên quan; mới có đề nghị về hình thức |

J06 không bị mặc định là luôn vô giá trị. Nếu sau này có bằng chứng bố cục khiến người dùng hiểu sai trạng thái hoặc không hoàn thành nhiệm vụ, cần mô tả lại nhu cầu và đánh giá. Với dữ kiện hiện tại, chưa có căn cứ đó.

### 10.3. Nhiệm vụ

1. Xác định nghĩa vụ bắt buộc mà từng hạng mục hỗ trợ.
2. Viết tiêu chí giá trị, rủi ro khi chưa xử lý và cấp thiết bằng câu hỏi có thể kiểm tra.
3. Ghi bằng chứng và phần chưa biết cho J01–J06; không điền điểm tùy ý cho dữ liệu thiếu.
4. Tính các chỉ số theo phần 9, nêu giới hạn.
5. Đề xuất nhóm việc và bước thực hiện tiếp; chỉ rõ phụ thuộc, quyền cần xác nhận và phần chưa thể cam kết lịch.
6. Nêu phép thử cần có trước khi coi nhóm sửa đáp ứng quy tắc.
7. Viết khuyến nghị không dùng tổng điểm để bù sai cấp hoặc sai điều kiện.

### 10.4. Tự đối chiếu: lỗi và chỉ số

Các sai lệch đã xác nhận:

| Phiếu | Sai lệch | Nghĩa vụ liên quan |
|---|---|---|
| F02 | Tiền hợp lệ, chứng từ đủ, đúng 20 triệu nhưng giao trưởng bộ phận lần đầu | R4 |
| F06 | Tiền 0 nhưng kiểm tra chứng từ và trả bổ sung trước | R1 |
| F07 | Chọn giám đốc và tạo công việc trước khi trả thiếu chứng từ | R2 |
| F08 | Tiền có phần lẻ vẫn được chọn cấp/tạo công việc | R1 |

Không gọi cả bốn là bốn sai cấp trong mẫu số đủ điều kiện.

Tập sai cấp lần đầu là F01–F05: 5 phiếu có tiền nguyên dương, đủ chứng từ và cấp đầu đã xác minh. Chỉ F02 sai trong tập.

```text
Tỷ lệ sai cấp lần đầu = 1/5 × 100% = 20%.

Chờ đã hoàn tất:
  F01 = 10 phút.
  F02 = 20 phút.
  F03 = 30 phút.
Trung bình = (10 + 20 + 30)/3 = 20 phút.
```

F04 có tuổi chờ đang mở được xác nhận 40 phút tại 10:00, báo riêng. F05 chưa xác minh được nguồn bắt đầu, không gán 0 hoặc tự coi đang mở 30 phút. F05 vẫn thuộc mẫu số sai cấp vì cấp đầu đã rõ.

Khoảng 20 phút của F02 thuộc người nhận lần đầu, không phải thời gian đến khi giám đốc bắt đầu. Không tính được thời gian phê duyệt cuối, tuân thủ SLA hoặc tiền làm lại từ dữ liệu này.

20% mô tả tập đủ điều kiện đã xác minh của bài. Không đủ căn cứ nói 20% toàn bộ phiếu sẽ sai hoặc dùng tỷ lệ này để tính tổn thất tiền.

### 10.5. Tự đối chiếu: hồ sơ tiêu chí

| Nhóm hạng mục | Giá trị có căn cứ | Rủi ro khi chưa xử lý | Cấp thiết và giới hạn |
|---|---|---|---|
| J01–J03 | Bảo vệ trực tiếp R1–R4 và công việc đúng cấp | Các kiểu sai đã quan sát có thể tiếp tục trong luồng đang nhận phiếu; phạm vi thực tế cần xác minh | Có lý do xem xét sớm; chưa có mức lưu lượng, hạn hay lịch đủ để cam kết ngày |
| J04 | Tránh báo sai chất lượng/chờ và hỗ trợ xác minh nguyên nhân | Mất lịch sử hoặc hiểu sai dữ liệu thiếu có thể làm quyết định ưu tiên sai | Nên gắn với các bước cần bằng chứng và trước khi công bố chỉ số; chưa có hạn riêng được cung cấp |
| J05 | Có giả thuyết giảm lỗi và làm lại từ phía gửi | Chưa biết tần suất, nguyên nhân hoặc mức ảnh hưởng nhiệm vụ | Chưa có căn cứ coi phải làm ngay; cần thử nhiệm vụ/làm rõ nhu cầu |
| J06 | Giá trị liên quan hình thức mới được đề nghị, chưa được chứng minh trong nhiệm vụ | Chưa có bằng chứng rủi ro nghiệp vụ từ bố cục hiện tại | Chưa có căn cứ về mốc hoặc hệ quả chậm trễ; cần làm rõ nếu muốn ưu tiên |

Không thể từ bảng này tạo một thứ hạng điểm chính xác của sáu hạng mục mà không bổ sung cách hiểu mức, ưu tiên đánh đổi và công sức. Có thể vẫn đề nghị bước tiếp vì J01–J03 gắn trực tiếp với các vi phạm đã xác nhận.

Không gán J05, J06 bằng “không có giá trị”. Kết luận đúng là mức bằng chứng hiện tại chưa hỗ trợ việc đưa chúng lên trước các nghĩa vụ có sai lệch rõ. Nếu bằng chứng đổi, phải đánh giá lại.

### 10.6. Tự đối chiếu: cách tổ chức bước tiếp

Một đề xuất có căn cứ:

1. **Xác minh phạm vi tác động và trách nhiệm xử lý các sai lệch đã biết.** Giữ dữ kiện, phiên bản và công việc đã tạo. Việc xử lý những phiếu đã sai và sửa cơ chế là hai phần cần theo dõi.
2. **Tổ chức J01–J03 thành nhóm sửa nghĩa vụ, kèm kiểm chứng toàn luồng.** Xác định nguyên nhân và thành phần trước khi chốt cách sửa. Có thể triển khai công việc nội bộ theo phụ thuộc, nhưng chỉ coi phạm vi đáp ứng khi đủ bằng chứng.
3. **Làm phần J04 cần thiết cho xác minh và đo cùng quá trình đó.** Không cần chờ một bảng theo dõi hoàn chỉnh mới đọc bằng chứng đang có; cũng không trì hoãn giữ lịch sử cần thiết đến lúc sau sửa.
4. **Làm rõ J05 bằng thử nhiệm vụ có câu hỏi cụ thể.** Nếu phát hiện vướng mắc có tác động hoặc là phụ thuộc của nhóm sửa, cập nhật phạm vi và thứ tự.
5. **Xem J06 theo bằng chứng tác vụ và năng lực thực hiện.** Không để đề nghị hình thức làm mờ việc cần bảo vệ quy tắc; không mặc định xóa hẳn khỏi danh sách.

Đề xuất chưa phải lịch triển khai. Chưa có công sức, năng lực, người có quyền và các phụ thuộc kỹ thuật đủ rõ để gắn tuần hoặc ngày.

Không bắt buộc J01 phải được lập trình trước J02 chỉ vì thời điểm thực thi R1 đứng trước R2. Cần bảo đảm thứ tự runtime đúng trong kết quả cuối, còn thứ tự công việc phụ thuộc vào thiết kế và khả năng thực hiện.

Một biện pháp tạm thời có thể cần được xem xét để không tiếp tục tác động sai, nhưng cách làm và quyền thực hiện phải được xác nhận. Bài không tự cho phép bỏ một bước hoặc chuyển mọi phiếu sang một cấp khác.

### 10.7. Tự đối chiếu: bằng chứng trước công nhận hoàn thành

Cần các ca tối thiểu minh họa:

| Tiền, đồng | Chứng từ | Kỳ vọng |
|---:|---|---|
| -1 | Thiếu | Dừng ở tiền; không chọn cấp |
| 0 | Đủ | Dừng ở tiền; không chọn cấp |
| 1 | Đủ | Trưởng bộ phận |
| 19.999.999 | Đủ | Trưởng bộ phận |
| 20.000.000 | Đủ | Giám đốc |
| 20.000.001 | Đủ | Giám đốc |
| 20.000.000,5 | Đủ | Dừng vì không nguyên; không chọn cấp |
| 19.000.000 | Thiếu | Trả lại trước chọn cấp/tạo công việc |
| 25.000.000 | Thiếu | Trả lại trước chọn cấp/tạo công việc |

Bảng là thiết kế kiểm chứng, không phải kết quả đã chạy trên một engine. Phải xem kết quả thô, cấp thực tế và bằng chứng thứ tự. Khi dùng payload, quy định đơn vị và kiểu số; số phần lẻ trong JSON dùng dấu chấm, không chứa dấu phân cách hàng nghìn.

Với trường hợp chứng từ chưa xác minh được, cần đáp án được xác nhận trước khi dùng làm tiêu chí đạt. Không tự đưa vào nhánh đủ.

Đối với dữ liệu đo, cần giữ cấp đầu sau sửa, phân biệt hồ sơ đang mở và chưa rõ bắt đầu, rồi dựng lại chỉ số từ nguồn có thể đối soát. Có công thức đúng chưa chứng minh nguồn đã đầy đủ.

### 10.8. Tự đối chiếu: khuyến nghị ngắn

> Đề nghị tập trung trước vào xác minh phạm vi tác động và nhóm sửa J01–J03 vì có sai lệch trực tiếp với R1–R4. Phần J04 cần gắn với kiểm chứng và đo đúng lịch sử, không bị tách thành việc làm báo cáo đẹp sau cùng. J05 và J06 còn cần bằng chứng về nhiệm vụ và tác động để so thứ tự. Chưa có cơ sở cam kết lịch hoặc tổng điểm chính xác; cần chốt trách nhiệm, phụ thuộc và công sức. Chỉ công nhận nhóm sửa đáp ứng sau khi các ca tiền, chứng từ, ngưỡng và công việc thực tế đều được kiểm chứng.

Khuyến nghị chọn bước tiếp có lý do, không tự phê duyệt triển khai hoặc khẳng định giá trị đã đạt.


## 11. Hai ví dụ độc lập về việc không để tổng điểm che nghĩa vụ

### Hoàn tiền và bản gửi lại

Dữ kiện độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai được gửi trùng.

Nếu mỗi yêu cầu được thực hiện đúng một lần, tổng hoàn là 500.000 đồng, giá trị còn lại sau hai lần hoàn là 400.000 đồng. Không tính bản gửi lại như lần hoàn mới để được tổng 700.000 đồng.

Một hạng mục “ngăn tác động hoàn lặp và đối soát trạng thái chưa rõ” cần được mô tả bằng yêu cầu nghiệp vụ, khóa nhận diện và bút toán, không chỉ bằng việc khóa một nút trên màn hình. Nếu vẫn có đường gửi lại từ tích hợp, thay đổi màn hình chưa chứng minh đã giải quyết nhu cầu.

Không tự khẳng định đã hoàn thừa 200.000 đồng chỉ vì có bản nhận trùng. Cần đối soát tác động thực tế. Sự khác biệt này ảnh hưởng tiêu chí rủi ro: vấn đề đã xác nhận và khả năng có tác động cần xác minh không có cùng mức bằng chứng.

Không dùng riêng số tiền làm khóa chống trùng; hai yêu cầu độc lập có thể cùng số tiền. Cách nhận diện và xử lý cùng khóa khác nội dung cần hợp đồng thực tế. Bài không đặt chính sách hoàn hoặc quyền hủy/bù giao dịch.

Nếu một đề xuất cho phép hoàn trùng nhưng có điểm thuận tiện cao, tổng điểm không làm nó phù hợp. Cần sửa quy tắc và chạy lại đúng ca đã để lọt sai sót.

### API giao hàng đến không tin cậy

Dữ kiện độc lập: sự kiện API giao hàng có thể sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện.

Một hạng mục “đối soát cặp mã và tránh tác động lặp” khác với “thay bố cục trạng thái giao hàng”. Muốn so giá trị và rủi ro, cần biết tác động nào có thể bị sai, nguồn nào xác minh và bước tiếp nào phụ thuộc.

Không coi bản nhận sau cùng là sự kiện nghiệp vụ mới nhất. Không có bản ghi chưa chứng minh hoạt động chưa xảy ra. Nếu chưa có hợp đồng thứ tự/trạng thái hoặc thời hạn chờ, cần làm rõ trước khi tự chấm cấp thiết theo một số phút.

Một phát hiện gửi trùng chưa tự chứng minh khách đã bị thông báo hai lần; cần đối soát nơi tạo tác động. Ngược lại, nếu đã có bằng chứng thông báo lặp, không hạ nó thành một lo ngại chung chỉ để một hạng mục khác có điểm cao hơn.

Hai ví dụ độc lập này không cộng vào mẫu số sai cấp hoặc phút chờ của duyệt phiếu. Chúng minh họa cùng nguyên tắc: tiêu chí phải gắn với kết quả, bằng chứng và nghĩa vụ của đúng tình huống.

## 12. Lưu quyết định ưu tiên và điều kiện xem xét lại

Một hồ sơ có thể dùng:

```text
Phạm vi và đối tượng đang được ưu tiên:
Mục tiêu và nghĩa vụ bắt buộc:
Tiêu chí, cách diễn giải và phiên bản:
Danh sách hạng mục cùng mức bằng chứng:
Giá trị, rủi ro và căn cứ cấp thiết:
Rủi ro của thay đổi:
Phụ thuộc, công sức và năng lực còn cần xác nhận:
Thứ tự hoặc bước tiếp được đề nghị:
Lý do và ý kiến còn khác:
Vai trò có quyền quyết định, trách nhiệm thực hiện cần xác nhận:
Điều kiện công nhận kết quả:
Điều kiện xem xét lại:
```

Những sự kiện có thể dẫn tới xem xét lại gồm:

- Phát hiện sai lệch mới hoặc phạm vi ảnh hưởng lớn hơn.
- Bằng chứng bác bỏ giả định tạo lợi ích.
- Một phụ thuộc được giải quyết hoặc trở thành điểm chặn.
- Mốc thực hiện được xác nhận thay vì chỉ được đề nghị.
- Dữ liệu chỉ số đầy đủ hơn và làm cách diễn giải thay đổi.
- Công sức, năng lực hoặc phạm vi đã được làm rõ khác dự kiến.

Không cần đảo thứ tự theo mọi ý kiến mới. Cần biết thông tin nào làm thay đổi căn cứ và ghi lý do. Không giữ thứ tự cũ chỉ vì đã trình bày đẹp nếu bằng chứng quan trọng đã đổi.

Khi chuyển từ ưu tiên sang lộ trình, giữ rõ phần đã quyết định, phần dự kiến và điều kiện còn mở. Một hạng mục đứng đầu chưa tự là lời hứa ngày hoàn thành; một hạng mục đứng sau vẫn cần được theo dõi nếu ảnh hưởng hoặc bằng chứng thay đổi.

Tiêu chí ưu tiên có ích khi người khác có thể truy từ thứ tự được đề nghị đến kết quả cần bảo vệ, rủi ro, thời điểm và dữ liệu. Nó giúp dùng năng lực thực hiện có chủ đích, đồng thời không để điểm số hoặc sức ép thay thế các nghĩa vụ nghiệp vụ.
