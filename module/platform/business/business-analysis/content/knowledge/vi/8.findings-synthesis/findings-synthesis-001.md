# Chuẩn hóa ghi chép và tách dữ kiện khỏi suy luận

Sau khảo sát, BA thường có lời kể, ảnh biểu mẫu, số liệu, câu hỏi và ý tưởng nằm chung trong ghi chép. Nếu tổng hợp bằng trí nhớ hoặc viết lại cho gọn mà mất nguồn, một suy đoán có thể biến thành “sự thật”, còn một đề xuất có thể bị hiểu là yêu cầu đã được chấp nhận.

Chuẩn hóa ghi chép giúp giữ rõ **ai hoặc nguồn nào cung cấp nội dung, điều gì thực sự được ghi nhận và điều gì do người phân tích kết luận**. Trong module BUSINESS_ANALYSIS, đây là nền tảng để xây BPMN, DMN, đặc tả, nghiệm thu, đối soát SQL và đánh giá giá trị có căn cứ.

Sau bài học, bạn có thể:

- Phân biệt quan sát, lời kể, dữ kiện nguồn, phép suy ra, giả thuyết, đề xuất và quyết định.
- Dùng cấu trúc ghi chép nhất quán mà vẫn giữ nghĩa và điều kiện của nội dung gốc.
- Liên kết phát hiện tổng hợp với bằng chứng, phép tính và câu hỏi còn mở.
- Sửa một ghi chép vượt quá bằng chứng mà không xóa mất thông tin hữu ích.

## 1. Vì sao cần giữ ranh giới giữa ghi nhận và diễn giải?

So sánh hai ghi chép:

> Hệ thống hoàn thừa do người dùng bấm lại. Cần thêm cấp duyệt.

Và:

> Người hỗ trợ nói báo cáo hiển thị 700.000 đồng tiền hoàn cho đơn O900 và cho rằng có xử lý lặp. Chưa đối chiếu giao dịch tại thời điểm ghi nhận. “Thêm cấp duyệt” là đề xuất của người hỗ trợ; nguyên nhân và phạm vi cần kiểm tra.

Ghi chép thứ hai chưa giải quyết vấn đề nhưng giữ đúng mức hiểu biết. Người tiếp tục công việc biết phải kiểm tra gì và không nhầm đề xuất với quyết định.

**Dữ kiện trong một nguồn không tự là toàn bộ thực tế.** Nhật ký xác nhận một hệ thống đã ghi một sự kiện; cần ý nghĩa, phạm vi và chất lượng nguồn để kết luận về nghiệp vụ. **Lời kể là dữ kiện về điều đã được nói**, còn nội dung được kể có thể cần kiểm chứng.

## 2. Phân loại nội dung theo vai trò trong lập luận

| Loại | Cách hiểu | Ví dụ |
|---|---|---|
| Quan sát trực tiếp | Điều người khảo sát nhìn hoặc nghe được trong điều kiện xác định | Người thực hiện mở hai hướng dẫn khi kiểm tra một hồ sơ |
| Lời kể/nhận định từ người tham gia | Nội dung một người hoặc nhóm cung cấp | Người tiếp nhận nói họ thường phải hỏi lại danh mục chứng từ |
| Dữ kiện từ nguồn | Giá trị hoặc bản ghi có thể tìm lại trong nguồn | Nhật ký mẫu có ba dòng nhận yêu cầu |
| Kết quả suy ra bằng quy tắc/phép tính | Kết luận dựa trên đầu vào và cách suy ra được nêu rõ | Hai giao dịch thành công 300.000 và 200.000 đồng có tổng 500.000 đồng |
| Giả thuyết | Cách giải thích hoặc quan hệ cần kiểm chứng | Báo cáo có thể cộng cả lần gửi lại |
| Đề xuất | Một hướng hành động hoặc khả năng đang được cân nhắc | Thêm cơ chế tra cứu kết quả yêu cầu |
| Quy tắc/yêu cầu | Phát biểu ràng buộc hoặc khả năng cần đáp ứng trong phạm vi | Cùng một yêu cầu gửi lại không tự tạo một ý định hoàn mới |
| Quyết định | Lựa chọn do vai trò có thẩm quyền thực hiện cho phạm vi cụ thể | Chọn một phương án sau khi xem bằng chứng và đánh đổi |
| Câu hỏi mở | Phần cần làm rõ trước một kết luận hoặc bước tiếp | Nguồn báo cáo lấy theo yêu cầu hay giao dịch? |
| Hành động | Công việc tiếp theo có kết quả và người phụ trách | Kiểm tra công thức báo cáo trên cùng kỳ chốt |

Một đoạn có thể chứa nhiều loại. Nên tách thành các mục liên kết, không ép nguyên đoạn vào một nhãn. Ví dụ, giữ lời kể ở một mục, tạo giả thuyết từ lời kể ở mục khác và gắn câu hỏi kiểm chứng.

### Suy luận không phải nội dung phải loại bỏ

BA cần suy luận để phân tích. Vấn đề là suy luận không có căn cứ, thiếu điều kiện hoặc bị trình bày như quan sát trực tiếp. Một phép tính rõ đầu vào có thể kiểm tra được; một kết luận nhân quả cần loại bằng chứng khác.

“Đã có nguồn” cũng chưa là một trạng thái đủ. Phải biết nguồn xác nhận điều gì và giới hạn của nó.

## 3. Cấu trúc ghi chép tối thiểu

Có thể dùng bảng, kho chung hoặc công cụ phù hợp. Không cần mỗi ghi chú thành một tài liệu riêng.

| Trường | Nội dung cần giữ |
|---|---|
| Mã ghi chú | Định danh ổn định để liên kết và theo dõi sửa đổi |
| Nguồn và vị trí | Người/vai trò, tài liệu, mã hồ sơ, dòng hoặc phần có thể tìm lại |
| Thời điểm thu thập | Khi BA nhận hoặc quan sát nội dung |
| Thời điểm/phạm vi nội dung | Kỳ, đơn vị, nhóm hồ sơ hoặc hiệu lực mà nội dung nói tới |
| Loại nội dung | Quan sát, lời kể, dữ kiện nguồn, suy ra, giả thuyết, đề xuất, quyết định… |
| Nội dung chuẩn hóa | Một phát biểu đủ nghĩa, giữ điều kiện và đơn vị |
| Bằng chứng hoặc căn cứ | Dữ liệu, ví dụ, phép tính, quy tắc hoặc liên kết hỗ trợ |
| Trạng thái | Mới ghi nhận, đã đối chiếu trong phạm vi, còn mâu thuẫn, chưa xác nhận hoặc đã được thay thế |
| Giới hạn/câu hỏi | Điều chưa chứng minh được và thông tin cần bổ sung |
| Hành động liên quan | Kết quả cần tạo, vai trò xử lý và mốc nếu đã thống nhất |

Nguồn có thể là người cung cấp nhưng chưa có quyền xác nhận quy tắc. Cần ghi vai trò và phạm vi thẩm quyền nếu điều đó ảnh hưởng nội dung. Không tự gắn nhãn “đã chốt” chỉ vì người phát biểu có chức danh cao.

### Tách thời điểm thu thập và thời điểm áp dụng

Một người trả lời hôm nay có thể kể sự cố tháng trước. Một tài liệu được nhận hôm nay có thể đã hết hiệu lực. Một bản tin nhận muộn có thể mô tả sự kiện xảy ra trước đó.

Ghi hai loại thời điểm giúp tránh đưa quy tắc hiện tại vào đánh giá một quyết định cũ hoặc sắp thứ tự nghiệp vụ theo thời gian nhận.

## 4. Quy trình chuẩn hóa mà không làm mất nghĩa

### Bước 1: giữ bản gốc có thể tham chiếu

Giữ đủ dấu vết về nguồn và cách ghi nhận theo điều kiện của nhiệm vụ. Với nội dung chỉ cần tóm tắt, không nhất thiết sao chép toàn bộ; cần đủ để kiểm tra điều kiện và nghĩa.

Nếu dùng dấu ngoặc kép, phải là lời được ghi chính xác. Nếu diễn đạt lại, ghi là tóm lược. Không biến một câu nhớ lại gần đúng thành trích dẫn nguyên văn.

### Bước 2: tách thành các phát biểu nhỏ

Mỗi mục nên tập trung một điều. Tách “phiếu chậm vì người dùng quên giấy tờ nên cần tự động nhắc” thành hiện tượng/lời kể, giả thuyết nguyên nhân và đề xuất. Liên kết các mục để người đọc hiểu quan hệ.

### Bước 3: làm rõ thuật ngữ, đơn vị và chủ thể

Thay “nó”, “bên kia”, “nhiều”, “nhanh” bằng cách diễn đạt cụ thể nếu nguồn cho phép. Nếu nguồn chưa đủ, ghi câu hỏi. Không tự điền một số lượng hoặc vai trò để làm câu có vẻ rõ hơn.

Giữ các từ có ảnh hưởng quy tắc: “dưới”, “từ”, “chỉ khi”, “trước”, “đủ chứng từ”. Việc bỏ một điều kiện khi tóm tắt có thể làm thay đổi kết quả.

### Bước 4: phân loại và gắn căn cứ

Ghi nội dung là lời kể hay dữ kiện trích từ bảng; suy luận dùng đầu vào và quy tắc nào. Nếu có hai nguồn khác nhau, giữ cả hai cùng phạm vi, không chọn một nguồn rồi xóa nguồn còn lại trước khi xác minh.

### Bước 5: kiểm tra mức kết luận

Hỏi:

- Kết luận nói về đúng đối tượng và phạm vi nguồn không?
- Có đang biến sự xuất hiện cùng lúc thành nguyên nhân không?
- Có đang coi bản ghi tiếp nhận là giao dịch hoàn tất không?
- Có đang dùng một trường hợp để nói về toàn tổ chức không?
- Có điều kiện hoặc giả định nào phải nêu để kết quả đúng?

### Bước 6: xác nhận và cập nhật trạng thái

Có thể kiểm tra lại cách hiểu với người cung cấp, đối soát nguồn hoặc làm việc với người có thẩm quyền phù hợp. Ghi nội dung nào được xác nhận, cho phạm vi nào và bằng cách nào.

Một người xác nhận “đó đúng là điều tôi nói” khác với sổ giao dịch xác nhận tiền đã chuyển. Một nhóm đồng ý một hướng khác với quyết định có hiệu lực. Không gộp tất cả thành một nhãn “đã xác nhận”.

## 5. Dùng nguồn và trạng thái để xử lý mâu thuẫn

Ví dụ, một người nói “đã hoàn 700.000 đồng” còn sổ giao dịch thể hiện 500.000 đồng. Chưa nên chỉ sửa câu đầu thành 500.000 rồi làm mất lời phản ánh. Có thể tạo:

- Ghi chú về lời kể và nguồn báo cáo được viện dẫn.
- Ghi chú về dữ kiện sổ giao dịch cùng phạm vi đối soát.
- Phát hiện chênh lệch giữa hai nguồn.
- Giả thuyết và hành động kiểm tra công thức hoặc thời điểm chốt.

Cách này giữ được lý do vấn đề xuất hiện và việc cần giải quyết. Nếu kiểm tra sau cho thấy lời kể dựa trên báo cáo sai, cập nhật trạng thái; không làm lịch sử trông như mọi người đã biết đúng ngay từ đầu.

### Không xếp nguồn theo một thứ tự tuyệt đối

Nguồn phù hợp phụ thuộc câu hỏi. Nhật ký nhận là căn cứ cho số lần nhận, nhưng không thay sổ giao dịch khi hỏi tiền đã hoàn. Chủ quy trình có thể xác nhận quy tắc, trong khi người vận hành có bằng chứng cách làm khác. Cần giữ rõ câu hỏi mà mỗi nguồn trả lời.

## 6. Ví dụ: ghi chú cho một kết quả suy ra

```text
Mã: N-04
Loại: Kết quả tính từ nguồn
Phạm vi: Đơn O900 tại thời điểm đối soát T0 của bài tập
Nguồn: Sổ giao dịch mẫu, các dòng F01 và F02
Nội dung: Tổng tiền hoàn thành công là 500.000 đồng
Căn cứ: 300.000 + 200.000; cả hai dòng có trạng thái SUCCEEDED
Điều kiện: Sổ đã được xác nhận đầy đủ trong phạm vi và mỗi mã có một dòng
Giới hạn: Không giải thích nguyên nhân báo cáo hiển thị 700.000 đồng
Bước tiếp: Kiểm tra nguồn, công thức và kỳ chốt báo cáo
```

Đây là mẫu cách ghi, không yêu cầu phải lưu thành tệp riêng. Số tính ra là một kết luận có thể tái lập, khác với một giả thuyết như “người dùng bấm hai lần làm hoàn thừa”.

Nếu điều kiện đầy đủ của sổ chưa được xác nhận, phải đổi cách phát biểu: “tổng các giao dịch thành công có trong nguồn đã cung cấp là 500.000 đồng; chưa xác nhận toàn bộ giao dịch”. Một điều kiện thay đổi làm mức kết luận thay đổi.

## 7. Thực hành: chuẩn hóa bộ ghi chép hoàn tiền

### Dữ kiện giả lập

- Đơn hàng `O900` trị giá **900.000 đồng**.
- Có hai yêu cầu hoàn độc lập: `R01` với **300.000 đồng**, `R02` với **200.000 đồng**.
- **Yêu cầu thứ hai R02 được gửi trùng** một lần với cùng định danh và nội dung.
- Cặp `(order_id, request_id)` nhận diện một yêu cầu nghiệp vụ trong bài.

**Nhật ký nhận:** mỗi dòng là một lần nhận, không phải một giao dịch thành công.

| log_id | order_id | request_id | amount_vnd | received_at |
|---|---|---|---:|---|
| L01 | O900 | R01 | 300.000 | 09:00:00 |
| L02 | O900 | R02 | 200.000 | 09:05:00 |
| L03 | O900 | R02 | 200.000 | 09:05:03 |

**Sổ giao dịch đã đối soát tại mốc T0:** mỗi mã giao dịch có đúng một dòng, `SUCCEEDED` xác nhận thành công.

| refund_id | order_id | request_id | amount_vnd | status |
|---|---|---|---:|---|
| F01 | O900 | R01 | 300.000 | SUCCEEDED |
| F02 | O900 | R02 | 200.000 | SUCCEEDED |

Bài xác nhận tại T0 không có giao dịch hoàn, khoản đang chờ hoặc điều chỉnh nào khác. Các thời điểm trong nhật ký cùng một ngày, cùng múi giờ. Phần giá trị đơn chưa hoàn được định nghĩa là giá trị đơn trừ tiền hoàn thành công; phép tính không tự xác định quyền được hoàn thêm theo chính sách thực tế.

### Đề bài

Bạn nhận các ghi chú chưa chuẩn hóa:

| Mã thô | Nội dung |
|---|---|
| R-01 | Người hỗ trợ nói: “Báo cáo ghi hoàn 700.000 đồng, chắc bị trả tiền hai lần cho yêu cầu thứ hai” |
| R-02 | Log có ba dòng nên có ba lần hoàn |
| R-03 | R02 nhận lại sau ba giây, do khách bấm liên tục |
| R-04 | Sổ chỉ có hai dòng, vậy mọi đơn hàng đều xử lý đúng |
| R-05 | Cộng 300.000 và 200.000 được 500.000; phần chưa hoàn là 400.000 |
| R-06 | Cần thêm duyệt tay, người hỗ trợ đề xuất vậy |
| R-07 | Báo cáo có thể cộng cả lần nhận lại; chưa xem công thức |
| R-08 | Kiểm tra báo cáo; ai làm cũng được, lúc nào rảnh làm |

Chưa có công thức báo cáo, nhật ký thao tác khách hàng hoặc bằng chứng tác nhân gửi lại. Chưa có quyết định chấp nhận thêm duyệt tay. Các nguồn dữ kiện đầy đủ cho bài là những gì được nêu ở trên.

Hãy thực hiện:

1. Tách từng ghi chú thành các phát biểu nhỏ theo loại: lời kể, dữ kiện, kết quả suy ra, giả thuyết, đề xuất hoặc hành động.
2. Viết lại ít nhất sáu ghi chú có nguồn, phạm vi, căn cứ và giới hạn.
3. Tính số lần nhận, số yêu cầu nghiệp vụ, số giao dịch thành công, tổng tiền hoàn và phần chưa hoàn.
4. Chỉ ra kết luận nào bị dữ kiện mẫu bác bỏ, kết luận nào chưa đủ bằng chứng.
5. Viết ba câu hỏi kiểm chứng và một hành động theo dõi dùng được.
6. Soạn đoạn tổng hợp ngắn để bàn giao cho người phân tích tiếp theo.

### Tự đối chiếu: tách nội dung

| Ghi chú thô | Cách tách và xử lý |
|---|---|
| R-01 | Tách lời kể về báo cáo 700.000 đồng khỏi giả thuyết giao dịch lặp; giữ người nói và cần kiểm tra báo cáo |
| R-02 | Dữ kiện ba dòng là đúng; suy ra ba lần chuyển tiền là sai trong phạm vi sổ đã đối soát |
| R-03 | Khoảng nhận ba giây được tính từ L02–L03; tác nhân khách bấm lại chưa có bằng chứng |
| R-04 | Hai dòng giao dịch là dữ kiện của O900; mở rộng sang mọi đơn hàng không có cơ sở |
| R-05 | Phép tính đúng nếu giữ nguồn, trạng thái và giả định đầy đủ đã cho |
| R-06 | Đề xuất của người hỗ trợ; chưa là yêu cầu hoặc quyết định được chấp nhận |
| R-07 | Giả thuyết có thể kiểm tra, phải giữ trạng thái chưa xem công thức |
| R-08 | Hành động quá mơ hồ; cần xác định kết quả, vai trò phụ trách và mốc phù hợp |

### Tự đối chiếu: ghi chú chuẩn hóa minh họa

| Mã | Loại và nội dung | Nguồn, căn cứ và giới hạn |
|---|---|---|
| N-01 | Lời kể: người hỗ trợ nói báo cáo hiển thị 700.000 đồng cho O900 | R-01; chưa có bản báo cáo/công thức để xác nhận chi tiết |
| N-02 | Dữ kiện: có ba lần nhận yêu cầu cho O900 | Nhật ký L01–L03; một dòng là một lần nhận, chưa phải giao dịch |
| N-03 | Kết quả theo khóa: có hai yêu cầu nghiệp vụ, R01 và R02; R02 nhận hai lần | Nhật ký và quy tắc cặp mã; nội dung hai lần R02 nhất quán theo đề |
| N-04 | Kết quả tính: có hai giao dịch thành công, tổng 500.000 đồng | Sổ F01–F02 đầy đủ tại T0; không suy rộng sang đơn khác |
| N-05 | Kết quả tính: phần giá trị đơn chưa hoàn là 400.000 đồng | 900.000 − 500.000 theo định nghĩa bài; chưa nói về quyền hoàn tiếp |
| N-06 | Kết quả thời điểm: L03 được nhận sau L02 ba giây | received_at; không chứng minh ai gửi hoặc thời điểm khách thao tác |
| N-07 | Giả thuyết: báo cáo có thể tính cả bản ghi nhận lại | Tổng nhật ký là 700.000; cần công thức để xác định cơ chế thật |
| N-08 | Đề xuất: người hỗ trợ muốn thêm duyệt tay | R-06; chưa có phân tích tác động hoặc quyết định chấp nhận |

Không nhất thiết dùng đúng mã hoặc cách chia này. Điều cần đạt là giữ loại nội dung, nguồn, điều kiện và giới hạn đủ rõ.

### Tự đối chiếu: kết quả và mức chắc chắn

```text
Lần nhận = 3
Yêu cầu nghiệp vụ = 2
Giao dịch thành công = 2
Tiền hoàn thành công = 300.000 + 200.000 = 500.000 đồng
Phần giá trị đơn chưa hoàn = 900.000 − 500.000 = 400.000 đồng
```

Trong phạm vi sổ đầy đủ của bài, nhận định đã chuyển 700.000 đồng hoặc đã có ba giao dịch thành công bị bác bỏ. Tác nhân gửi lại, nguyên nhân công thức báo cáo và tình trạng mọi đơn khác chưa được xác định.

Việc tổng nhật ký trùng con số người hỗ trợ nói không chứng minh báo cáo thật dùng đúng phép cộng đó. Đây là một hướng kiểm tra. Nếu sau đó được cung cấp truy vấn xác nhận cộng từng lần nhận, mới có căn cứ mô tả cơ chế trực tiếp.

### Tự đối chiếu: câu hỏi và hành động

Ba câu hỏi phù hợp:

- Báo cáo lấy nguồn nào, dùng công thức và phạm vi thời điểm nào cho “tiền đã hoàn”?
- Khi nối các nguồn, một giao dịch có bị lặp theo nhiều dòng nhận yêu cầu không?
- Thành phần nào gửi lại R02 và nhật ký nào có thể xác nhận, nếu điều này ảnh hưởng vấn đề cần giải quyết?

Một hành động dùng được có thể là:

> Vai trò phụ trách báo cáo phối hợp với người hiểu dữ liệu kiểm tra nguồn và công thức của dòng O900 tại cùng mốc T0; bàn giao phép tính tái lập cùng giải thích đơn vị dòng. Người phụ trách cụ thể và mốc hoàn thành cần được thống nhất với các bên, chưa tự coi là cam kết đã có.

Không cần điều tra tác nhân gửi lại nếu nó không ảnh hưởng quyết định hiện tại; có thể ưu tiên công thức và định nghĩa trước. Một câu hỏi có thể hợp lệ nhưng chưa phải việc cần làm ngay.

### Tự đối chiếu: đoạn tổng hợp

> Với O900 tại T0, nhật ký có ba lần nhận nhưng chỉ hai yêu cầu theo khóa đã cho, trong đó R02 nhận lại. Sổ đã đối soát xác nhận hai giao dịch thành công tổng 500.000 đồng; phần giá trị đơn chưa hoàn là 400.000 đồng theo định nghĩa bài. Người hỗ trợ nói báo cáo hiển thị 700.000 đồng; chưa có công thức để xác nhận cơ chế chênh lệch. Chưa có bằng chứng tác nhân gửi lại hoặc nhu cầu thêm duyệt tay. Bước tiếp theo là kiểm tra nguồn, công thức và đơn vị của báo cáo trên cùng phạm vi.

## 8. Truy vết từ ghi chú tới phát hiện và yêu cầu

Có thể dùng quan hệ:

```text
Nguồn
  → Ghi chú đã chuẩn hóa
      → Phát hiện hoặc mâu thuẫn
          → Câu hỏi/giả thuyết kiểm chứng
              → Quy tắc, yêu cầu hoặc quyết định đã xác nhận
```

Không phải mọi ghi chú đi hết chuỗi. Có mục chỉ là bối cảnh; có giả thuyết bị bác bỏ; có đề xuất không được chọn. Giữ lý do giúp người đọc tránh khởi động lại cùng một tranh luận mà không biết kết quả trước đó.

### Ví dụ về điều kiện bị mất khi viết lại

Trong tình huống phiếu chi độc lập, “đủ điều kiện từ 20 triệu thuộc giám đốc” phải giữ cả điều kiện: kiểm tra số tiền là số nguyên dương trước; nếu hợp lệ nhưng thiếu chứng từ thì trả lại trước chọn cấp; chỉ phiếu hợp lệ, đủ chứng từ mới phân cấp dưới 20 triệu cho trưởng bộ phận hoặc từ 20 triệu cho giám đốc.

Viết lại thành “các phiếu còn lại gửi giám đốc” làm mất điều kiện và có thể nhận cả dữ liệu sai hoặc thiếu hồ sơ. Một ghi chú đẹp, ngắn hơn nhưng đổi nghĩa không đạt chất lượng.

Tương tự, khi ghi về thời gian chờ và tỷ lệ sai cấp, phải giữ định nghĩa, mẫu số, mốc thời gian và phạm vi; không rút thành “quy trình nhanh, ít sai” nếu nguồn chưa chứng minh điều đó.

## 9. Quản lý sửa đổi và câu hỏi mở

Khi có bằng chứng mới, cập nhật kết luận và liên kết, giữ đủ dấu vết thay đổi quan trọng. Nếu một ghi chú bị thay thế, nêu bởi nội dung nào và vì sao. Không cần giữ mọi lỗi gõ, nhưng không nên xóa một giả thuyết đã bác bỏ như thể nó chưa từng định hướng công việc.

Câu hỏi mở nên có:

- Điều cần biết và quyết định chịu ảnh hưởng.
- Nguồn hoặc vai trò có khả năng trả lời.
- Bằng chứng mong đợi.
- Người theo dõi và mốc nếu đã thống nhất.
- Trạng thái cùng phần được phép làm tiếp khi chưa có câu trả lời.

Nếu chưa xác định người sở hữu hoặc mốc, ghi rõ là cần thống nhất. Một ô trống được che bằng “sẽ xem sau” dễ khiến vấn đề mất khỏi công việc tiếp theo.

## 10. Kiểm tra trước khi tổng hợp hoặc bàn giao

- Mỗi phát biểu quan trọng có nguồn và phạm vi tìm lại được không?
- Lời kể có được ghi là lời kể, tránh biến thành kết quả đã đối soát không?
- Phép tính có đầu vào, đơn vị, quy tắc và giả định rõ không?
- Giả thuyết nguyên nhân có được tách khỏi hiện tượng không?
- Đề xuất và quyết định có khác trạng thái, đúng người xác nhận không?
- Các điều kiện như trước/sau, dưới/từ, hợp lệ/đủ hồ sơ có được giữ nguyên nghĩa không?
- Mâu thuẫn và phần chưa biết có câu hỏi cùng việc tiếp theo không?
- Kết luận có vượt nguồn, mẫu hoặc thời điểm quan sát không?

Ghi chép chuẩn hóa giúp người khác tiếp tục phân tích mà không cần đoán BA đã nghĩ gì. Nó cũng giúp chính người viết thay đổi kết luận khi có bằng chứng mới, trong khi vẫn giữ rõ căn cứ của nhu cầu, quy tắc và yêu cầu được đưa ra.