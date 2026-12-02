# Khi nào cần xử lý telemetry trong hạ tầng của mình

Một số yêu cầu không thể chờ tới lúc dữ liệu đã vào nền tảng quan sát: thông tin nhạy cảm phải được loại trước khi ra ngoài một ranh giới, logs khối lượng lớn cần được chọn lọc sớm, hoặc cùng nguồn phải được chuẩn hóa trước khi gửi tới nhiều đích.

Xử lý telemetry trong hạ tầng của mình đưa một phần trách nhiệm đó tới nơi tổ chức kiểm soát đường dữ liệu. Với Datadog Observability Pipelines, một thành phần Worker có thể được triển khai trong môi trường của tổ chức để nhận, xử lý và chuyển dữ liệu theo những nguồn, processor cùng đích được hỗ trợ.

Đổi lại, bạn phải vận hành thêm một chặng có tài nguyên, queue, secret, khả năng lỗi và trách nhiệm dữ liệu riêng. Bài học giúp xác định khi nào lợi ích đủ rõ để nhận trách nhiệm đó, thay vì triển khai chỉ vì có thêm một sản phẩm trong danh mục.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định yêu cầu phải xử lý trước ranh giới gửi dữ liệu.
- Phân biệt xử lý ở ứng dụng, Agent, Worker và pipeline phía Datadog.
- Mô tả vai trò dữ liệu cùng trách nhiệm vận hành của Worker.
- Đánh giá các bài toán chọn lọc, chuẩn hóa và nhiều đích.
- Tính đến buffer, backpressure, lỗi đích và dữ liệu nhạy cảm trong quá trình xử lý.
- Lập một thử nghiệm có tiêu chí về dữ liệu, tài nguyên và mức sử dụng.
- Ghi rõ khả năng nào cần xác nhận theo sản phẩm cùng phiên bản.

Telemetry là khái niệm rộng gồm metrics, logs và traces. Bài này dùng logs để minh họa. Không suy ra một pipeline logs hoặc một phiên bản Worker tự xử lý được mọi loại telemetry theo cùng schema.

## 2. Một mô hình đường dữ liệu

```mermaid
flowchart LR
    A[Nguồn hoặc collector] --> B[Worker trong hạ tầng tổ chức]
    B --> C[Chọn lọc / chuẩn hóa / xử lý được hỗ trợ]
    C --> D[Đích Datadog]
    C --> E[Đích khác nếu được hỗ trợ và cấu hình]
```

Cấu hình, quản lý và quan sát Worker là những trách nhiệm khác với nơi payload đi qua. Kiểm tra cả dữ liệu nghiệp vụ, metadata quản lý và telemetry của chính Worker khi đánh giá ranh giới.

Không chỉ nhìn vị trí Worker rồi kết luận mọi loại dữ liệu đều ở lại nội bộ. Cần vẽ đầy đủ các kết nối và đích thật sự.

### Bản thân Worker không tạo khả năng quan sát từ dữ liệu chưa có

Nếu ứng dụng chưa instrument thao tác cần theo dõi hoặc không ghi một sự kiện, một chặng xử lý phía sau không tự tạo lại bằng chứng gốc.

Worker có thể xử lý những dữ liệu đã nhận theo khả năng hỗ trợ. Định nghĩa telemetry ở nguồn vẫn là nền tảng.

## 3. Bốn vị trí xử lý có trách nhiệm khác nhau

| Vị trí | Điểm mạnh theo mục đích | Điều cần cân nhắc |
| --- | --- | --- |
| Ứng dụng | Biết ngữ nghĩa và có thể không ghi dữ liệu không cần thiết ngay từ đầu | Cần thay mã hoặc cấu hình logging/instrumentation |
| Agent hoặc collector gần nguồn | Chọn nguồn, multiline và những xử lý được hỗ trợ tại điểm thu | Cấu hình có thể phân tán trên nhiều nơi |
| Worker trong hạ tầng tổ chức | Áp chính sách trên luồng tập trung hoặc nhiều nguồn trước đích | Thêm năng lực vận hành và điểm nghẽn cần thiết kế |
| Pipeline phía Datadog | Chuẩn hóa để dùng trong nền tảng sau tiếp nhận | Dữ liệu đã đi qua ranh giới gửi tới chặng đó |

Không phải mọi quy tắc đều cần một Worker. Nếu một thay đổi nhỏ ở ứng dụng hoặc Agent đã đáp ứng yêu cầu, đó có thể là phương án đủ rõ và ít thành phần hơn.

Nếu yêu cầu cần một điểm áp dụng chính sách chung cho nhiều nguồn, một lớp xử lý riêng có thể có giá trị. Chọn theo yêu cầu và bằng chứng vận hành.

## 4. Trường hợp 1: dữ liệu phải được xử lý trước khi ra ngoài

Giả sử tổ chức yêu cầu một loại token không được đi tới các đích quan sát ngoài một phạm vi đã xác định. Xử lý chỉ sau ingestion ở đích không đáp ứng điều kiện “trước khi rời phạm vi”.

Cần xác định:

```text
Ranh giới là gì?
Dữ liệu nào không được vượt qua?
Nguồn có thể loại ngay trước khi ghi không?
Những đường nào có thể đi vòng qua Worker?
Khi quy tắc xử lý lỗi, dữ liệu được giữ, chặn hay loại thế nào?
```

Ưu tiên không ghi secret ở nguồn. Nếu vẫn có nhu cầu xử lý tập trung, Worker cần nằm trước đúng điểm chuyển dữ liệu theo thiết kế và mọi đường liên quan phải được kiểm tra.

### Không chỉ che một field hiển thị

Token có thể nằm trong thuộc tính đã parse, raw message, URL hoặc chuỗi payload lồng. Che một field chưa chứng minh các bản sao khác đã được xử lý.

Các buffer, file tạm, debug output hoặc mẫu chẩn đoán ở chặng trước xử lý cũng cần được xem xét. Quy tắc “đã che trước đích” không tự có nghĩa raw data chưa từng tồn tại trong hạ tầng.

### Hành vi lỗi phải phù hợp chính sách

Nếu masking không thực hiện được, tự gửi raw như fallback có thể vi phạm yêu cầu ban đầu. Nếu chọn chặn hoặc loại, phải biết tác động tới độ bao phủ và cách phát hiện.

Không để một quyết định quan trọng phụ thuộc vào hành vi mặc định chưa được thử.

## 5. Trường hợp 2: khối lượng cần được giảm trước ingestion đích

Một nguồn access logs rất lớn có thể chứa nhiều record lặp hoặc ít giá trị cho câu hỏi vận hành. Chọn lọc sớm có thể giảm lưu lượng đi ra cùng mức dữ liệu ở đích, tùy mô hình sản phẩm.

Những lựa chọn cần đánh giá theo khả năng hỗ trợ:

- Loại một lớp record không cần thiết.
- Giảm debug chỉ trong phạm vi đã xác định.
- Chọn mẫu một nhóm dữ liệu phù hợp với mục tiêu.
- Giảm trường không cần gửi.
- Tạo thống kê hoặc biến đổi khác nếu phiên bản có khả năng phù hợp.

Mỗi lựa chọn thay đổi bằng chứng còn giữ. Không dùng sampling logs như một cách duy trì sổ ghi đầy đủ của mọi giao dịch nếu yêu cầu đó chưa được đáp ứng.

### Giảm record không đồng nghĩa giảm byte cùng tỷ lệ

Nếu loại nhiều record nhỏ nhưng giữ ít record rất lớn, phần byte giảm có thể khác phần số lượng. Chuẩn hóa thêm field hoặc đổi format cũng ảnh hưởng kích thước.

Đo cả số record, byte và dữ liệu đầu ra thực tế. Không lấy một tỷ lệ lọc nhân thẳng vào toàn hóa đơn rồi coi đó là mức tiết kiệm đã được xác nhận.

### Index exclusion ở đích là một quyết định khác

Loại khỏi index có thể giảm phần dữ liệu được giữ để tìm, nhưng dữ liệu có thể đã đi qua ingestion và các bước trước đó. Nếu mục tiêu là trước khi gửi hoặc trước ingestion, phải đặt xử lý đúng chặng.

## 6. Trường hợp 3: chuẩn hóa nhiều nguồn trước nhiều đích

Nhiều nhóm có thể dùng tên field, severity hoặc đơn vị khác nhau. Nếu cùng dữ liệu cần đi tới nhiều đích, xử lý tập trung có thể giúp tránh viết nhiều bộ quy tắc không nhất quán.

Ví dụ hợp đồng chung:

```text
Service chuẩn.
Environment chuẩn.
Timestamp có timezone rõ.
HTTP status riêng với log severity.
Thời lượng số cùng đơn vị.
ID giữ đúng biểu diễn.
```

Giá trị nằm ở hợp đồng dữ liệu có người quản lý, không chỉ ở việc đổi mọi field về cùng tên.

### Giới hạn khi nguồn đã mất thông tin

Một ID đã bị cắt hoặc một P95 cục bộ đã thay cho mọi quan sát không thể tự được Worker khôi phục đầy đủ.

Chuẩn hóa phải tôn trọng ngữ nghĩa nguồn. Đổi tên duration sang `_ms` không tự đổi giây thành mili giây, và gộp mọi status vào một field có thể trộn severity với HTTP code.

## 7. Trường hợp 4: định tuyến tới nhiều đích

Một tổ chức có thể cần gửi những tập dữ liệu khác nhau tới nền tảng quan sát, lưu trữ hoặc một hệ thống phân tích được hỗ trợ. Worker có thể là một điểm áp dụng routing theo điều kiện phù hợp.

Trước khi dùng, xác nhận:

- Nguồn và đích cụ thể có được phiên bản hỗ trợ không?
- Protocol và xác thực nào được dùng?
- Record nào đi tới một đích, record nào đi nhiều đích?
- Những bước xử lý phải chạy trước mọi nhánh là gì?
- Nếu một đích chậm hoặc lỗi, các nhánh còn lại bị ảnh hưởng ra sao?

Không suy từ sơ đồ có hai mũi tên rằng hai đích nhận cùng lúc hoặc có bảo đảm ghi đồng thời.

### Fan-out có thể tăng tổng lưu lượng

Nếu cùng record được gửi đầy đủ tới hai đích, tổng dữ liệu đầu ra có thể tăng so với một đích. Những phép lọc hoặc giảm field trước nhánh ảnh hưởng cả khối lượng lẫn nội dung.

Cần biết mục đích từng bản sao và vòng đời dữ liệu. Đừng gọi multi-destination là một biện pháp giảm chi phí nếu chưa đo tổng hệ thống.

## 8. Khi nhu cầu còn đơn giản

Một ứng dụng xuất JSON đúng schema, chỉ cần một nguồn logs và một đích có thể đã đáp ứng mục tiêu với cấu hình nguồn cùng pipeline sẵn có.

Những dấu hiệu chưa cần thêm lớp vận hành riêng:

- Quy tắc cần sửa tốt nhất ở nguồn vì liên quan ngữ nghĩa nghiệp vụ.
- Cấu hình Agent hiện có đã đủ phạm vi xử lý được yêu cầu.
- Dữ liệu nhỏ và không có yêu cầu trước ranh giới mà hệ hiện tại chưa đáp ứng.
- Không có người chịu trách nhiệm cho Worker, nâng cấp và ứng phó lỗi.
- Chưa xác định câu hỏi hoặc số liệu để đánh giá lợi ích.

Điều này không ngăn việc thử có phạm vi. Nó giúp tránh biến một giả định chưa được đo thành phụ thuộc mới trên đường telemetry.

## 9. Trách nhiệm vận hành mà Worker mang thêm

| Nhóm trách nhiệm | Câu hỏi cần có câu trả lời |
| --- | --- |
| Năng lực | CPU, bộ nhớ, đĩa và mạng cần bao nhiêu theo dữ liệu đại diện? |
| Khả dụng | Worker lỗi hoặc bảo trì thì nguồn làm gì? |
| Buffer | Dữ liệu chờ ở đâu, giới hạn và khi đầy ra sao? |
| Backpressure | Nguồn có thể chờ hoặc retry theo protocol không? |
| Secret | Ai quản lý credential nguồn, đích và việc thay thế? |
| Cấu hình | Quy tắc được kiểm thử, triển khai và trả lại như thế nào? |
| Quan sát | Làm sao biết pipeline đang mất hoặc làm sai dữ liệu? |
| Dữ liệu | Raw, bản xử lý và những bản sao có vòng đời gì? |

Không chỉ tính tài nguyên khi hoạt động bình thường. Đích ngừng nhận hoặc một burst lớn có thể thay đổi queue cùng mức sử dụng rõ rệt.

## 10. Buffer, backpressure và bảo đảm dữ liệu

Một nguồn dùng protocol có xác nhận cùng retry có đặc tính khác một nguồn gửi UDP. Worker không thể khôi phục datagram chưa từng nhận.

Khi có buffer, cần biết:

```text
Đơn vị và dung lượng giới hạn.
Lưu trong bộ nhớ hay trên đĩa theo cấu hình.
Dữ liệu nào còn raw tại thời điểm đệm.
Điều gì xảy ra khi đầy.
Hành vi sau restart hoặc mất đĩa.
Chính sách retry và nguy cơ trùng.
```

Không từ tên sản phẩm suy ra bảo đảm exactly-once hoặc giữ vô hạn. Khả năng giao nhận phụ thuộc source, destination, cấu hình cùng những điều kiện lỗi.

### Một đích lỗi có thể ảnh hưởng nguồn

Theo topology và cơ chế buffer, một nhánh chậm có thể tạo backlog hoặc ảnh hưởng các nhánh khác. Cần thử những tình huống đó bằng dữ liệu lab.

Nếu giải pháp là drop theo chính sách, ghi rõ dữ liệu nào mất và tín hiệu nào báo. Nếu là chờ, đánh giá tác động lên collector hoặc ứng dụng phía trước.

## 11. Vị trí triển khai quyết định ranh giới thật

Worker có thể ở một vùng mạng hoặc môi trường do tổ chức quản lý. Vị trí hợp lý phụ thuộc nguồn, đích và điều kiện dữ liệu.

Cần vẽ:

- Những nguồn nào kết nối tới Worker.
- Có đường gửi trực tiếp nào bỏ qua xử lý không.
- Dữ liệu hoặc metadata nào đi tới hệ quản lý cấu hình.
- Những kết nối giám sát và debug của Worker.
- Nơi buffer hoặc bản sao nằm.
- Các nhánh dữ liệu sau processor.

Một quy tắc áp dụng cho nhánh A không tự bảo vệ nhánh B nếu nhánh B được tách trước đó. Đặt những xử lý bắt buộc ở đúng vị trí trong topology.

Không chỉ đánh giá đường chính trên dashboard; kiểm tra cả đường lỗi và chẩn đoán có thể mang payload.

## 12. Ví dụ một luồng trước ranh giới gửi

Giả sử nguồn lab có record với:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "level": "INFO",
  "route": "/orders/123",
  "authorization": "fake-test-token-001",
  "message": "Lab order processed"
}
```

Yêu cầu của bài toán:

- Token giả phải được loại ở mọi nhánh đầu ra của luồng thử.
- Route cần được chuẩn hóa theo hợp đồng công việc nếu dùng để phân nhóm.
- Service cùng env phải còn đúng.
- Record giữ được nội dung cần điều tra.
- Chỉ những đích được xác nhận mới nhận bản xử lý.

Một thứ tự logic có thể là:

```text
Nhận record
→ parse theo schema nguồn
→ áp xử lý dữ liệu bắt buộc
→ chuẩn hóa các field theo hợp đồng
→ lựa chọn hoặc routing theo chính sách
→ gửi tới những đích đã cấu hình.
```

Đây là mô hình thiết kế, không phải cấu hình Worker có thể nạp trực tiếp. Không dùng schema của một phiên bản hoặc một công cụ pipeline khác để mặc định cho sản phẩm hiện tại.

### Kiểm tra quan trọng

Nếu processor lỗi với payload không hợp lệ, điều gì xảy ra? Nếu raw message còn chứa token giả trong một bản sao khác, yêu cầu đã đạt chưa? Nếu route thật không theo mẫu, có âm thầm tạo nhiều giá trị động không?

Những câu hỏi này cần fixture cùng đầu ra mong đợi trước khi thử dữ liệu thật.

## 13. Đánh giá tổng chi phí và giá trị

Lợi ích có thể gồm giảm dữ liệu gửi đi, giảm một phần mức sử dụng đích hoặc giảm số bộ quy tắc phải bảo trì. Phía tăng thêm có thể gồm:

- Tài nguyên Worker.
- Đĩa đệm và mạng.
- Triển khai khả dụng theo nhu cầu.
- Công việc quản lý, nâng cấp và trực xử lý.
- Mức sử dụng sản phẩm liên quan.
- Khối lượng ở những đích bổ sung.

So sánh trên cùng workload, cùng độ bao phủ và cùng câu hỏi vận hành. Giảm chi phí nhờ vô tình bỏ logs quan trọng không phải một kết quả tốt.

Mức giá và cơ chế tính phụ thuộc phiên bản, sản phẩm cùng điều khoản. Dùng dữ liệu đại diện và thông tin hiện hành khi ra quyết định thực tế; bài không đưa tỷ lệ tiết kiệm chung.

## 14. Thử nghiệm có tiêu chí trước khi mở rộng

Chọn một nguồn lab hoặc một tập dữ liệu đã được phép, có cả record bình thường và những trường hợp lỗi format.

Đặt tiêu chí:

| Nhóm | Ví dụ tiêu chí cần xác nhận |
| --- | --- |
| Dữ liệu | Field quan trọng đúng, unit đúng, ID không bị mất |
| Chính sách | Dữ liệu giả cần che không còn ở những nhánh trong phạm vi |
| Routing | Đúng record tới đúng đích, không gửi trùng ngoài thiết kế |
| Hiệu năng | Tài nguyên và độ trễ nằm trong ngân sách đã chọn |
| Lỗi | Đích dừng, queue đầy hoặc Worker restart có hành vi đã hiểu |
| Quan sát | Có thể thấy drop, lỗi và backlog theo khả năng triển khai |
| Mức sử dụng | Đo được đầu vào, đầu ra và tác động tổng thể |

Không cần bắt đầu bằng tải lớn. Trước hết xác nhận logic với một số record có dấu mốc, sau đó mới đo tải đại diện theo phạm vi thử.

## 15. Phân biệt khả năng cần xác nhận với yêu cầu tự đặt

Những tên như source, processor, destination hoặc pipeline có thể xuất hiện trong nhiều sản phẩm. Chúng không bảo đảm cùng cú pháp và hành vi.

Trước khi triển khai Datadog Observability Pipelines, xác nhận:

- Phiên bản Worker cùng cơ chế cấu hình.
- Loại telemetry thực sự được hỗ trợ.
- Nguồn, đích và protocol cụ thể.
- Processor cần dùng cùng giới hạn của nó.
- Quản lý secret, buffer và khả dụng.
- Site, quyền sử dụng cùng mức sử dụng sản phẩm.

Đừng lấy một file cấu hình của công cụ khác hoặc một thế hệ triển khai cũ rồi chỉ đổi tên dịch vụ. Bài học này thiết kế quyết định kiến trúc; phần triển khai phải theo đúng hợp đồng phiên bản.

## 16. Một cách ra quyết định

Có thể lần theo các câu hỏi:

1. Có yêu cầu xử lý trước một ranh giới mà hệ hiện tại chưa đáp ứng không?
2. Có thể giải quyết đúng và bền ở ứng dụng hoặc Agent hiện có không?
3. Có cần chính sách chung cho nhiều nguồn hoặc nhiều đích không?
4. Khối lượng cùng lợi ích đã được đo đủ để đánh giá chưa?
5. Tổ chức có thể vận hành thêm đường dữ liệu này không?
6. Sản phẩm cùng phiên bản hỗ trợ những thao tác cần thiết không?
7. Thử nghiệm chứng minh dữ liệu và hành vi lỗi đáp ứng thiết kế chưa?

Một câu trả lời “có cần giảm logs” chưa đủ. Cần biết giảm loại nào, trước điểm nào và dữ liệu nào phải còn để điều tra.

Một câu trả lời “cần kiểm soát dữ liệu” cũng chưa đủ nếu vẫn có đường gửi trực tiếp bỏ qua Worker.

## 17. Trường hợp tổng hợp

Một hệ thống có nhiều nhóm phát logs với schema khác nhau. Tổ chức muốn loại một trường không được phép trước các đích ngoài mạng đã định nghĩa, giảm health-check logs ít giá trị, và gửi một tập đã xử lý tới hai hệ thống được hỗ trợ.

Worker có thể đáng xem xét vì có yêu cầu trước ranh giới và chính sách chung nhiều nguồn. Nhưng thiết kế cần chứng minh:

- Mọi nguồn thuộc phạm vi đi qua đúng đường.
- Trường bị loại ở cả hai nhánh cùng những bản sao liên quan.
- Health-check errors quan trọng không bị loại do quy tắc quá rộng.
- Dữ liệu còn đủ để tạo chỉ số hoặc điều tra theo mục tiêu.
- Một đích bị chậm có hành vi đã hiểu với nguồn và đích còn lại.
- Tài nguyên, mức sử dụng và người phụ trách đã rõ.

Nếu những điều kiện đó chưa được xác nhận, một sơ đồ nhiều mũi tên chưa phải giải pháp sẵn sàng vận hành.

## 18. Mẫu ghi quyết định

```text
Vấn đề vận hành và dữ liệu:
Nguồn / loại telemetry:
Ranh giới phải xử lý trước:
Những khả năng hệ hiện tại đã có:

Lý do cần Worker hoặc lý do chưa cần:
Phiên bản cùng source / processor / destination cần xác nhận:
Hợp đồng field và dữ liệu phải giữ:
Dữ liệu phải loại cùng phạm vi bản sao:

Topology và các đường đi vòng:
Buffer / retry / drop / backpressure:
Khả dụng cùng người phụ trách:
Secret và quyền:
Quan sát chính pipeline:

Workload thử:
Tiêu chí dữ liệu và hành vi lỗi:
Đầu vào / đầu ra cùng mức sử dụng:
Giới hạn còn tồn tại:
Điều kiện mở rộng hoặc đánh giá lại:
```

Mẫu không phải cấu hình sản phẩm. Không đưa credential hoặc payload nhạy cảm vào ghi chú.

## 19. Bài tập thực hành tư duy

Một nhóm đã loại debug logs khỏi index Datadog nhưng muốn giảm dữ liệu trước khi ra khỏi hạ tầng. Họ đề xuất thêm Worker, vẫn giữ một đường Agent gửi trực tiếp làm fallback. Khi masking lỗi, fallback gửi raw để không mất log. Chưa có thử nghiệm khi đích thứ hai ngừng nhận.

Hãy trả lời:

1. Index exclusion có đáp ứng yêu cầu trước ranh giới không?
2. Đường gửi trực tiếp có ảnh hưởng chính sách bắt buộc thế nào?
3. Hành vi fallback raw có nhất quán với yêu cầu masking không?
4. Những field và bản sao nào cần được thử?
5. Cần hiểu buffer, backpressure và hành vi nhiều đích ra sao?
6. Chi phí nào ngoài lượng logs ở index phải được đo?
7. Khi nào có thể giải quyết một phần nhu cầu ngay ở ứng dụng hoặc Agent?
8. Những khả năng nào cần xác nhận theo phiên bản trước khi triển khai?

Bài làm đạt yêu cầu khi giữ đúng ranh giới, không giả định Worker bảo đảm mọi đường dữ liệu và nêu được tiêu chí thử có thể kiểm chứng.

## 20. Tự kiểm tra

1. Khi nào xử lý sau ingestion không đáp ứng vị trí chính sách cần áp dụng?
2. Worker khác xử lý ở ứng dụng, Agent hoặc pipeline phía Datadog ở trách nhiệm nào?
3. Vì sao telemetry rộng hơn một pipeline logs cụ thể?
4. Giảm số record khác giảm byte và tổng chi phí như thế nào?
5. Multi-destination cần được thử những hành vi lỗi nào?
6. Buffer cùng retry có thể mang những giới hạn và rủi ro trùng nào?
7. Vì sao vị trí Worker chưa đủ để kết luận mọi dữ liệu ở lại nội bộ?
8. Khi nào một lớp xử lý riêng chưa tạo giá trị rõ?
9. Bằng chứng nào giúp quyết định mở rộng một thử nghiệm thành đường vận hành?

Hãy trả lời bằng yêu cầu, vị trí, topology và dữ liệu đo được. Xử lý telemetry trong hạ tầng của mình có giá trị khi nó đáp ứng một điều kiện rõ ràng và đi cùng khả năng vận hành đường dữ liệu đó một cách có kiểm chứng.
