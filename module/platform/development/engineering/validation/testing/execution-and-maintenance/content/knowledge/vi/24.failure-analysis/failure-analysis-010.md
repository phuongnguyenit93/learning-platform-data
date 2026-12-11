# Ghi kết luận, mức độ chắc chắn và bước kiểm chứng tiếp theo

Phân tích một test thất bại không kết thúc ở việc tìm thấy một dòng log đáng chú ý hoặc đưa ra một nguyên nhân có vẻ hợp lý. Kết quả điều tra cần cho người đọc biết **điều gì đã được quan sát, kết luận nào được bằng chứng hỗ trợ, mức độ chắc chắn đến đâu và cần làm gì tiếp theo để xác nhận hoặc bác bỏ nhận định đó**. Cách ghi này giúp đội phát triển, kiểm thử và vận hành đưa ra quyết định nhất quán, tránh biến giả thuyết thành sự thật chỉ vì nó xuất hiện đầu tiên.

Trong hoạt động tổ chức và vận hành kiểm thử, kết luận phân tích thất bại là một phần của bằng chứng kiểm thử và hồ sơ defect. Nó cần liên kết với test run, commit hoặc artifact, môi trường, log, report và reproduction bundle. Bài học này hướng dẫn cách phân biệt sự kiện với diễn giải, biểu đạt mức độ chắc chắn, ghi nhận giới hạn và đề xuất bước kiểm chứng tiếp theo có thể thực hiện được.

## 1. Tách sự kiện, diễn giải và kết luận

Một báo cáo điều tra tốt phân biệt ba lớp thông tin:

| Lớp thông tin | Nội dung | Ví dụ |
| --- | --- | --- |
| Sự kiện quan sát được | Dữ liệu trực tiếp từ lần chạy, có nguồn và thời điểm | Request `PUT /orders/17` trả HTTP 500; log service ghi exception `NullReferenceException` |
| Diễn giải | Ý nghĩa có thể rút ra từ các sự kiện | Nhánh xử lý cập nhật đơn hàng đã truy cập một giá trị null |
| Kết luận | Nhận định hiện tại sau khi đánh giá bằng chứng và giả thuyết khác | Lỗi nhiều khả năng nằm ở xử lý dòng giảm giá thiếu kiểm tra null; cần kiểm chứng với payload tối giản và log ở nhánh tính giá |

Không viết diễn giải như thể đó là sự kiện. Ví dụ, log cho thấy một exception xảy ra sau request không tự chứng minh request đó là nguyên nhân. Có thể một tác vụ nền hoặc request trước đó đã làm thay đổi trạng thái. Hãy dùng từ ngữ thể hiện đúng quan hệ đã quan sát: “xảy ra sau”, “có liên quan”, “phù hợp với giả thuyết” hoặc “được xác nhận bởi phép thử”.

### Ghi nguồn cho từng nhận định

Mỗi sự kiện quan trọng nên trỏ tới nguồn cụ thể:

- Test run ID, test case ID, attempt và shard.
- Commit SHA hoặc artifact digest được kiểm tra.
- Tên report, log, screenshot, video, HAR hoặc trace ID.
- Timestamp, timezone và correlation/request ID nếu có.
- Môi trường, cấu hình, dataset và phiên bản công cụ.

Nếu một nhận định không có nguồn kiểm chứng, ghi rõ đó là thông tin do người báo cáo cung cấp, giả định hoặc suy luận. Không tạo đường dẫn bằng chứng giả định và không mô tả một file chưa được thu thập như thể đã có.

## 2. Phân biệt triệu chứng, nguyên nhân trực tiếp và nguyên nhân gốc

Các khái niệm này thường bị dùng lẫn nhau:

- **Triệu chứng (symptom):** điều người dùng hoặc test quan sát được, như màn hình báo lỗi, response 500 hoặc assertion thất bại.
- **Nguyên nhân trực tiếp (proximate cause):** hành vi hoặc điều kiện gần nhất tạo ra triệu chứng, như phép tính nhận giá trị null mà không xử lý.
- **Yếu tố góp phần (contributing factor):** điều kiện làm lỗi dễ xuất hiện hoặc khó phát hiện, như dữ liệu seed thiếu trường hoặc fixture không cô lập.
- **Nguyên nhân gốc (root cause):** điểm yếu trong thiết kế, triển khai, quy trình hoặc kiểm soát đã cho phép lỗi hình thành và tồn tại.

Không phải cuộc điều tra nào cũng đủ bằng chứng để xác định nguyên nhân gốc. Nếu mới xác định được triệu chứng và một nguyên nhân trực tiếp có khả năng, hãy nói đúng phạm vi đó. Có thể ghi “nguyên nhân gốc chưa được xác nhận” và nêu câu hỏi còn mở.

Ví dụ: test thanh toán thất bại do API trả 500. Log cho thấy hàm tính chiết khấu nhận `discount=null`. Payload tái hiện tối giản xác nhận giá trị null làm exception xuất hiện. Đây là bằng chứng mạnh cho nguyên nhân trực tiếp. Nhưng nếu chưa biết vì sao schema hoặc validation cho phép giá trị null đi vào hàm, chưa thể kết luận nguyên nhân gốc là thiếu validation ở API, sai dữ liệu seed hay lỗi tương thích giữa hai service.

## 3. Đánh giá mức độ chắc chắn

Mức độ chắc chắn mô tả sức mạnh của bằng chứng hỗ trợ một kết luận. Nó không phải mức độ nghiêm trọng của defect và cũng không phải cảm giác chủ quan của người điều tra.

Có thể dùng ba mức định tính thống nhất:

| Mức độ | Khi sử dụng | Cách diễn đạt phù hợp |
| --- | --- | --- |
| Cao (high) | Kết quả được tái hiện ổn định; bằng chứng trực tiếp nối điều kiện với hành vi lỗi; giả thuyết cạnh tranh quan trọng đã được kiểm tra | “Đã xác nhận trong điều kiện…” hoặc “Bằng chứng hiện có xác nhận…” |
| Trung bình (medium) | Nhiều dấu hiệu độc lập cùng ủng hộ một giả thuyết, nhưng còn thiếu một phép thử phân biệt hoặc chưa loại trừ hết phương án khác | “Nhiều khả năng…” hoặc “Giả thuyết phù hợp nhất hiện tại là…” |
| Thấp (low) | Có một dấu hiệu gián tiếp, lỗi khó tái hiện hoặc dữ liệu còn thiếu; vẫn còn nhiều giả thuyết hợp lý | “Có thể…” hoặc “Đây là hướng điều tra ban đầu…” |

Nếu tổ chức dùng thang điểm số, cần định nghĩa cách chấm và hiệu chỉnh bằng các vụ việc đã đóng. Không gán một con số như 87% chỉ vì nó tạo cảm giác chính xác. Một nhãn định tính có giải thích thường hữu ích hơn xác suất không có mô hình dữ liệu hỗ trợ.

### Bằng chứng nào làm tăng hoặc giảm độ chắc chắn?

Độ chắc chắn thường tăng khi:

- Lỗi tái hiện được bằng lệnh, dữ liệu và môi trường đã ghi nhận.
- Failure oracle xác định đúng cùng exception, assertion hoặc mã lỗi ban đầu.
- Trace hoặc log nối được đầu vào với nhánh xử lý và kết quả lỗi.
- Một thay đổi có kiểm soát làm lỗi biến mất, và hoàn tác thay đổi làm lỗi xuất hiện lại.
- Các giả thuyết cạnh tranh quan trọng đã được thử và không phù hợp với kết quả.

Độ chắc chắn giảm khi:

- Chỉ có một lần chạy hoặc chỉ có thông báo lỗi tổng quát.
- Log bị thiếu, timestamp không đồng bộ hoặc correlation ID không nối được sự kiện.
- Môi trường tái hiện khác đáng kể môi trường lỗi ban đầu.
- Retry làm test pass nhưng chưa xác định được yếu tố gây chập chờn.
- Nhiều thay đổi được áp dụng cùng lúc nên không xác định được yếu tố quyết định.
- Có thể giải thích cùng một dữ kiện bằng nhiều giả thuyết khác nhau.

Đánh giá lại độ chắc chắn khi có bằng chứng mới. Không giữ nhãn “cao” chỉ vì kết luận đó đã được ghi trong ticket trước đây.

## 4. Xây dựng và so sánh các giả thuyết

Trước khi chốt nguyên nhân, liệt kê các giả thuyết có thể giải thích cùng một triệu chứng. Không cần tạo danh sách dài; ưu tiên các giả thuyết có khả năng và có thể kiểm chứng.

Ví dụ test API đôi lúc trả 500:

| Giả thuyết | Bằng chứng đang ủng hộ | Bằng chứng còn thiếu hoặc có thể bác bỏ |
| --- | --- | --- |
| H1: payload thiếu trường bắt buộc | Request lỗi có trường `discount` là null; stack trace đi qua hàm tính giá | Chạy cùng payload sau khi thêm giá trị hợp lệ và kiểm tra lỗi có biến mất không |
| H2: cache chứa dữ liệu cũ | Lỗi thường xuất hiện sau khi cập nhật dữ liệu; log ghi cache hit | Tắt hoặc làm mới cache trong môi trường test có kiểm soát rồi so sánh |
| H3: race condition giữa hai cập nhật | Lỗi thường xuất hiện khi hai request chạy gần nhau | Chạy tuần tự và chạy đồng thời với cùng dữ liệu, lưu trace thời điểm |
| H4: dependency bên ngoài không ổn định | Có một số request timeout tới service khác | Đối chiếu trace, status và thời lượng của dependency trong lần lỗi |

Một giả thuyết tốt có thể tạo ra dự đoán cụ thể. Ví dụ H1 dự đoán rằng payload tối giản vẫn lỗi khi `discount=null` và hết lỗi khi trường được cung cấp giá trị hợp lệ. H3 dự đoán rằng lỗi có thể biến mất khi serialize hai cập nhật. Dùng các dự đoán đó để thiết kế phép thử phân biệt.

Không chọn giả thuyết chỉ vì nó dễ sửa. Một workaround có thể làm test xanh nhưng không chứng minh nguyên nhân đã được hiểu.

## 5. Thiết kế bước kiểm chứng tiếp theo

Mỗi kết luận chưa chắc chắn nên dẫn tới một bước kiểm chứng có thể trả lời câu hỏi còn mở. Một bước tốt cần có:

1. **Câu hỏi:** điều gì đang cần xác nhận hoặc bác bỏ?
2. **Thao tác:** thay đổi hoặc phép đo cụ thể sẽ được thực hiện.
3. **Điều kiện giữ nguyên:** môi trường, dữ liệu, commit, cấu hình hoặc seed cần cố định.
4. **Kết quả dự kiến:** quan sát nào ủng hộ từng giả thuyết.
5. **Người phụ trách và thời hạn:** ai thực hiện và khi nào cần cập nhật.
6. **Tiêu chí dừng:** điều kiện để xác nhận, bác bỏ hoặc chuyển hướng điều tra.

Ví dụ:

| Câu hỏi | Bước kiểm chứng | Kết quả phân biệt |
| --- | --- | --- |
| Giá trị null có trực tiếp gây lỗi không? | Chạy payload tối giản với `discount=null`, sau đó chỉ thay trường này bằng giá trị hợp lệ | Nếu lỗi chỉ xuất hiện ở trường hợp null và cùng stack trace, H1 được củng cố |
| Cache cũ có phải điều kiện cần không? | Dùng cùng payload và trạng thái dữ liệu, so sánh cache hit với cache được làm mới | Nếu chỉ lỗi khi cache hit, H2 được củng cố |
| Lỗi có phụ thuộc cạnh tranh cập nhật không? | So sánh hai request chạy tuần tự và đồng thời, giữ dữ liệu và phiên bản cố định | Nếu chỉ lỗi khi chồng lấn, H3 được củng cố |

Tránh bước “chạy lại xem còn lỗi không” nếu không nêu rõ điều kiện nào cần giữ và kết quả nào sẽ thay đổi kết luận. Chạy lại có thể xác nhận tính tái hiện, nhưng thường không phân biệt được các nguyên nhân.

### Ưu tiên phép thử có sức phân biệt cao

Khi có nhiều giả thuyết, chọn phép thử tạo ra kết quả khác nhau giữa chúng. Nếu cả H1 và H2 đều dự đoán test sẽ pass sau một lần deploy mới, triển khai lại không giúp phân biệt hai giả thuyết. Một thử nghiệm thay riêng giá trị null hoặc trạng thái cache có thể có giá trị thông tin cao hơn.

Ưu tiên phép thử ít tác động, dễ hoàn tác và chạy trên dữ liệu giả lập. Với thay đổi có rủi ro tới môi trường dùng chung, cần thực hiện trong môi trường kiểm thử phù hợp và theo quy trình phê duyệt của tổ chức.

## 6. Ghi rõ giới hạn và điều chưa biết

Một kết luận đáng tin cậy phải nêu phạm vi mà bằng chứng hỗ trợ và những điều chưa được kiểm tra. Các giới hạn thường gặp gồm:

- Chỉ tái hiện trên một phiên bản browser, runtime hoặc runner.
- Chỉ quan sát được trên staging, chưa xác minh ở production.
- Dataset dùng để tái hiện đã được ẩn danh hoặc rút gọn.
- Lỗi chập chờn có tần suất thấp nên số lần chạy chưa đủ lớn.
- Network trace không lưu response body hoặc log backend không có correlation ID.
- Test bị retry trước khi artifact đầu tiên được thu thập.
- Một dependency bên ngoài không thể kiểm soát trong môi trường tái hiện.

Không suy rộng từ một trường hợp sang mọi môi trường nếu chưa kiểm tra. Ví dụ, “lỗi xảy ra trên Chrome phiên bản X trong staging” chính xác hơn “ứng dụng lỗi trên mọi browser”. Nêu rõ điều kiện chưa thử giúp người nhận biết phần nào cần kiểm chứng tiếp.

Nếu dữ liệu thiếu khiến không thể kết luận, ghi `chưa đủ bằng chứng` thay vì ép chọn một nguyên nhân. Trạng thái chưa xác định là một kết quả điều tra hợp lệ khi nó đi kèm danh sách dữ liệu còn thiếu và kế hoạch thu thập.

## 7. Ví dụ hoàn chỉnh về kết luận có mức độ chắc chắn

Giả sử một integration test cập nhật đơn hàng thất bại trên staging. Bằng chứng gồm JUnit report, request ID, log backend và payload đã làm sạch. Phân tích cho thấy request có `discount: null`, stack trace dừng ở hàm tính giá. Payload tối giản tái hiện cùng exception 5/5 lần. Khi chỉ thay `discount` bằng `0`, test pass 5/5 lần. Tuy nhiên, chưa xác định vì sao validation ở API không từ chối null.

Kết luận có thể viết:

> **Kết luận hiện tại — mức độ chắc chắn cao đối với nguyên nhân trực tiếp:** Payload cập nhật đơn hàng có `discount=null` làm hàm tính giá phát sinh `NullReferenceException`. Điều này được tái hiện 5/5 lần bằng payload tối giản; khi chỉ thay giá trị discount bằng `0`, lỗi không xuất hiện trong 5/5 lần chạy. Bằng chứng: test run `run-8421`, test `ORDER-UPDATE-07`, request `req-7f31a2`, log `application.log` và reproduction bundle `order-update-null-discount`.
>
> **Giới hạn:** Chưa xác định vì sao lớp validation chấp nhận giá trị null và liệu các endpoint cập nhật khác có cùng hành vi hay không. Kết luận hiện tại xác nhận nguyên nhân trực tiếp trong đường xử lý này, chưa xác nhận nguyên nhân gốc ở cấp thiết kế API.
>
> **Bước tiếp theo:** Nhóm API kiểm tra schema và validation của endpoint, bổ sung test cho null/field omitted/giá trị hợp lệ, sau đó chạy lại trên cùng commit và môi trường staging. Nếu validation đã được cấu hình đúng, kiểm tra mapping giữa request model và hàm tính giá. Chủ sở hữu: nhóm API; kết quả cần cập nhật trong ticket defect.

Ví dụ này tách rõ điều đã chứng minh, điều còn thiếu và hành động tiếp theo. Nó không tuyên bố mọi endpoint đều lỗi hoặc kết luận thiếu validation là nguyên nhân gốc khi chưa có bằng chứng.

## 8. Mẫu ghi kết luận trong defect hoặc test report

Có thể dùng mẫu sau để chuẩn hóa cách bàn giao:

```markdown
## Kết luận phân tích

- **Triệu chứng:** [điều test/người dùng quan sát được]
- **Phạm vi:** [test ID, run ID, commit/artifact, môi trường]
- **Nguyên nhân trực tiếp:** [đã xác nhận / giả thuyết / chưa rõ]
- **Nguyên nhân gốc:** [đã xác nhận / chưa xác nhận / chưa điều tra]
- **Mức độ chắc chắn:** [Cao / Trung bình / Thấp]
- **Cơ sở:** [bằng chứng và liên kết tới log/report/trace]
- **Giả thuyết khác:** [các khả năng còn lại và trạng thái kiểm tra]
- **Giới hạn:** [môi trường, dữ liệu, số lần chạy, nguồn log còn thiếu]
- **Bước kiểm chứng tiếp theo:** [thao tác, điều kiện giữ nguyên, kết quả kỳ vọng]
- **Người phụ trách:** [owner]
- **Thời hạn cập nhật:** [ngày/giờ và múi giờ]
```

Không để các trường quan trọng ở dạng trống mà không giải thích. Nếu không áp dụng, ghi `không áp dụng`; nếu chưa biết, ghi `chưa xác định` và chỉ rõ ai sẽ điều tra. Đặt liên kết tới bằng chứng đã được lưu trong kho có quyền truy cập phù hợp; không dán token, dữ liệu cá nhân hoặc payload nhạy cảm vào ticket.

## 9. Cập nhật kết luận khi có bằng chứng mới

Điều tra thường diễn ra qua nhiều vòng. Không ghi đè lịch sử nhận định theo cách làm mất lý do của quyết định trước đó. Mỗi cập nhật nên có thời điểm, người cập nhật, bằng chứng mới, thay đổi về mức độ chắc chắn và tác động tới bước tiếp theo.

Ví dụ lịch sử:

| Phiên bản | Bằng chứng mới | Thay đổi trong nhận định |
| --- | --- | --- |
| V1 | Một lần HTTP 500, log chưa đủ correlation | Mức thấp; có thể do ứng dụng hoặc dependency |
| V2 | Trace nối request với exception ở hàm tính giá | Mức trung bình; nghi ngờ dữ liệu đầu vào |
| V3 | Payload tối giản tái hiện ổn định; thay riêng trường null làm lỗi biến mất | Mức cao đối với nguyên nhân trực tiếp |
| V4 | Review schema cho thấy validation không áp dụng cho endpoint này | Củng cố nguyên nhân gốc liên quan thiếu validation; cần kiểm tra các endpoint cùng model |

Các phiên bản trong bảng chỉ minh họa. Khi bằng chứng mới bác bỏ kết luận trước, cập nhật thẳng thắn và ghi rõ lý do. Không giữ một giả thuyết chỉ vì đã có nhiều thời gian đầu tư vào nó.

## 10. Chuyển kết luận thành hành động kiểm thử và bảo trì

Kết luận phân tích cần tạo ra hành động cụ thể trong test suite hoặc quy trình vận hành:

- **Defect đã xác nhận:** tạo hoặc liên kết ticket, ghi điều kiện tái hiện và tiêu chí chấp nhận bản sửa.
- **Regression test:** thêm test nhắm vào invariant hoặc điều kiện đã gây lỗi, ưu tiên dữ liệu tối giản và assertion rõ.
- **Flaky test:** lưu lịch sử attempt, seed, runner và tần suất lỗi; xác định yếu tố timing, dữ liệu hoặc tài nguyên trước khi thay đổi retry policy.
- **Thiếu bằng chứng:** cải thiện việc thu thập log, trace, screenshot, correlation ID hoặc metadata ở đúng điểm phát sinh.
- **Lỗi môi trường:** cập nhật cấu hình, health check, fixture hoặc bước chuẩn bị môi trường; xác minh thay đổi không che defect sản phẩm.
- **Rủi ro phạm vi rộng:** xác định test hồi quy và phiên bản/nhóm môi trường cần kiểm tra thêm.

Mỗi hành động cần owner, thời hạn, tiêu chí hoàn thành và liên kết về kết luận. Không coi việc tạo ticket hoặc thêm retry là đã giải quyết defect. Sau bản sửa, chạy test tái hiện, test hồi quy liên quan và các kiểm tra môi trường cần thiết; ghi kết quả vào cùng hồ sơ.

## 11. Những lỗi thường gặp khi viết kết luận

| Cách ghi chưa tốt | Vấn đề | Cách viết tốt hơn |
| --- | --- | --- |
| “Backend bị lỗi” | Không nêu service, request hoặc bằng chứng | “Request `req-...` tới service order trả 500; log liên kết ghi exception tại hàm tính giá” |
| “Do cache” | Giả thuyết bị trình bày như sự thật | “Cache là giả thuyết mức trung bình; chưa có phép thử so sánh cache hit và cache miss” |
| “Đã fix” | Không nói đã kiểm tra bằng điều kiện nào | “Bản sửa pass test tái hiện 10/10 lần trên staging với commit…” |
| “Không tái hiện được” | Không nêu điều kiện hoặc số lần thử | “Không tái hiện trong 20 lần chạy trên runner X; chưa thử runner Y và dữ liệu snapshot Z” |
| “Flaky, tăng retry” | Che triệu chứng nhưng không xác định nguyên nhân | “Test thất bại 2/30 lần; cần đối chiếu seed, thời gian chờ và trạng thái tài nguyên trước khi thay retry policy” |
| “Nguyên nhân gốc là người dùng nhập sai” | Đổ lỗi, không phân tích cơ chế bảo vệ | “Validation hiện không xử lý trường hợp này; cần xác định yêu cầu nghiệp vụ và vị trí kiểm tra đầu vào” |

Kết luận nên trung tính, cụ thể và tập trung vào hệ thống, điều kiện và bằng chứng. Tránh quy trách nhiệm cá nhân khi dữ liệu chỉ chứng minh hành vi kỹ thuật.

## 12. Tiêu chí hoàn thành

Một báo cáo kết luận phân tích thất bại có thể bàn giao khi:

- Sự kiện quan sát được được tách khỏi diễn giải và kết luận.
- Triệu chứng, nguyên nhân trực tiếp, yếu tố góp phần và nguyên nhân gốc được phân biệt rõ.
- Mức độ chắc chắn có tiêu chí và được giải thích bằng bằng chứng.
- Các giả thuyết cạnh tranh quan trọng và cách kiểm tra chúng được ghi nhận.
- Giới hạn về môi trường, dữ liệu, số lần chạy và nguồn bằng chứng được nêu rõ.
- Bước kiểm chứng tiếp theo có câu hỏi, thao tác, điều kiện, kết quả kỳ vọng, owner và thời hạn.
- Kết luận liên kết tới test run, commit/artifact và reproduction evidence.
- Hành động sửa lỗi, regression test hoặc cải thiện thu thập bằng chứng có tiêu chí xác nhận.

Trước khi đóng một đợt điều tra, hãy nhờ một người chưa tham gia đọc kết luận và trả lời ba câu hỏi: họ có phân biệt được sự kiện với giả thuyết không, họ có thể tìm được bằng chứng hỗ trợ không, và họ có biết chính xác bước tiếp theo là gì không? Nếu câu trả lời còn mơ hồ, bổ sung nguồn, giới hạn hoặc phép thử phân biệt. Một kết luận tốt giúp người khác tiếp tục công việc mà không phải suy đoán lại toàn bộ quá trình điều tra.
