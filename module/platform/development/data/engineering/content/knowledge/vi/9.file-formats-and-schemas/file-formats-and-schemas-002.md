# Thiết kế kiểu dữ liệu, độ chính xác số và biểu diễn thời gian

Một mã khách hàng chỉ gồm chữ số vẫn có thể cần kiểu chuỗi để giữ số 0 đầu. Một amount đọc qua số thực có thể đã mất chính xác trước khi được ép lại thành decimal. Một timestamp có đủ năm, tháng, ngày và giờ vẫn chưa xác định được thời điểm nếu thiếu quy ước múi giờ.

Thiết kế kiểu dữ liệu là thiết kế cách giữ và diễn giải giá trị qua toàn bộ pipeline. Trong Data Engineering, hợp đồng phải đi qua nguồn, tệp, engine xử lý, kho dữ liệu hoặc lakehouse và giao diện tiêu thụ. Spark, các engine được dbt sử dụng, kiểm tra chất lượng, lineage và DataOps cần giữ cùng nghĩa khi thu thập, biến đổi theo lô hoặc thời gian thực, thử lại và tính lại lịch sử.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Chọn kiểu từ nghĩa, miền giá trị và phép toán thay vì chỉ từ mẫu hiện tại.
- Phân biệt số nguyên, thập phân chính xác và số thực xấp xỉ.
- Xác định precision, scale và chính sách làm tròn cho số liệu cần chính xác.
- Bảo toàn định danh và số lớn qua các định dạng trao đổi.
- Phân biệt ngày lịch, giờ địa phương, instant và epoch.
- Thiết kế kiểm tra round-trip và chuyển kiểu qua nhiều engine.

## 2. Mỗi trường cần một hợp đồng ngữ nghĩa

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Nghĩa | Trường đại diện cho khái niệm nào? |
| Miền giá trị | Âm được không, lớn nhất bao nhiêu, có giá trị đặc biệt không? |
| Đơn vị | VND, đơn vị tiền khác, mét, mili giây hay phần trăm? |
| Phép toán | Tính tổng, chia tỷ lệ, sort, join hay chỉ tra cứu? |
| Thiếu dữ liệu | Null, trường vắng và chuỗi rỗng có nghĩa gì? |
| Chính xác | Cần chính xác thập phân, sai số cho phép hay độ phân giải thời gian nào? |
| Vòng đời | Có thể đổi kiểu, đổi đơn vị hoặc sửa lịch sử thế nào? |
| Giao diện | Nguồn, định dạng, parser, engine và consumer hiểu kiểu ra sao? |

Kiểu vật lý như `BIGINT`, `VARCHAR` hoặc `TIMESTAMP` là một phần câu trả lời. Nó không thay thế đơn vị, trạng thái thiếu hoặc quy tắc hiệu lực.

Một kiểu rộng hơn có thể tránh một số lỗi tràn nhưng không sửa nghĩa sai. Dùng chuỗi cho mọi trường cũng không tự giữ đúng dữ liệu nếu parser, so sánh và quy tắc chuẩn hóa không nhất quán.

## 3. Định danh và chuỗi

### 3.1. Mã chỉ gồm số không tự là đại lượng số

Mã `0017` có thể khác `17`. Số tài khoản, mã đơn hoặc mã bưu chính có thể không dùng phép cộng/trừ. Chọn kiểu chuỗi khi đó là định danh theo hợp đồng nguồn.

Cần xác định độ dài, bộ ký tự, phân biệt chữ hoa/thường và phạm vi namespace. Chuyển mọi mã về chữ thường hoặc bỏ dấu cách có thể gộp những mã vốn khác nhau nếu nguồn không cho phép quy tắc đó.

### 3.2. Unicode, byte và độ dài hiển thị

Số byte, số code point và số ký tự người dùng nhìn thấy không luôn giống nhau. Giới hạn `VARCHAR(n)` hoặc độ dài chuỗi được engine hiểu theo cơ chế cụ thể; định dạng tệp và kết nối còn có encoding riêng.

Cần kiểm tra tên có dấu, ký tự ngoài bộ cơ bản và các biểu diễn Unicode liên quan nếu sản phẩm dùng chúng. Chuẩn hóa Unicode có thể hữu ích theo một chính sách rõ, nhưng không tự thay đổi khóa mà không đánh giá ảnh hưởng join và đối soát.

### 3.3. So sánh và collation

Cùng chuỗi có thể được sort/so sánh theo collation khác nhau. Nếu khóa cần phân biệt hoa/thường hoặc ký tự cụ thể, phải giữ quy tắc qua nguồn, engine và đích.

Không dùng thứ tự chữ của mã để suy thứ tự nghiệp vụ hoặc phiên bản, trừ khi hợp đồng thực sự định nghĩa vậy. Chuỗi `'10'` và `'2'` không có thứ tự giống số 10 và 2 trong mọi phép sort chuỗi.

## 4. Số nguyên, decimal và số thực

| Nhóm kiểu | Mục tiêu | Điều cần chú ý |
|---|---|---|
| Số nguyên | Giá trị rời rạc chính xác trong miền kiểu | Tràn, dấu, đơn vị và phép chia |
| Decimal/numeric thập phân | Giữ số thập phân chính xác trong precision/scale thiết kế | Giới hạn, làm tròn và kiểu của biểu thức |
| Floating point | Biểu diễn xấp xỉ với miền độ lớn rộng | Sai số nhị phân, giá trị đặc biệt và thứ tự tính |

Tên kiểu và giới hạn khác theo engine. `NUMERIC` không khai báo giới hạn ở một nền tảng có thể khác `DECIMAL` có precision tối đa cố định ở nền tảng khác. Cần kiểm tra các miền thực tế thay vì chỉ so tên.

### 4.1. Số nguyên

Số nguyên phù hợp cho số lượng rời rạc, phiên bản hoặc amount ở đơn vị nhỏ nhất khi chính sách như vậy được xác định. Nhưng phải dự báo miền sau tổng hợp và tăng trưởng.

Một số lượng từng dòng có thể vừa kiểu nhỏ, nhưng tổng nhiều dòng hoặc tích số lượng × đơn giá có thể vượt. Phép ép kiểu sau khi biểu thức đã tràn không khôi phục được giá trị; cần kiểu phù hợp trước phép tính và kiểm tra kết quả.

Phép chia số nguyên cũng có hành vi khác theo hệ thống hoặc cách viết. Muốn tính tỷ lệ thập phân, cần kiểu và quy tắc rõ, không giả định `1 / 3` luôn trả phần lẻ mong muốn.

### 4.2. Decimal không tự có nghĩa tiền

Decimal chỉ là cách biểu diễn số. Để amount có nghĩa cần thêm loại tiền, đơn vị, thành phần và quy tắc làm tròn. Số 100 theo đồng và số 100 theo nghìn đồng không tương đương dù cùng kiểu.

Nếu dùng nhiều loại tiền, không cộng trực tiếp thành một tổng có nghĩa mà thiếu quy tắc quy đổi và mốc tỷ giá. Hợp đồng kiểu phải giữ thông tin cần thiết; bài không đặt một quy tắc tiền tệ chung cho mọi dự án.

### 4.3. Số thực xấp xỉ

Các giá trị thập phân như 0,1 thường không có biểu diễn nhị phân hữu hạn trong floating point. Trong nhiều môi trường, tính 0,1 + 0,2 rồi so bằng tuyệt đối với 0,3 có thể không cho kết quả người dùng kỳ vọng.

Floating point có thể phù hợp đo lường, khoa học hoặc mô hình chấp nhận sai số. Với số liệu yêu cầu chính xác thập phân, cần cân nhắc decimal hoặc số nguyên theo đơn vị quy định.

Cần có chính sách cho NaN, vô cực và sai số nếu chúng có thể xuất hiện. Thứ tự cộng phân tán có thể làm phần sai số thay đổi; không mặc định kết quả phải giống từng bit nếu workload không có bảo đảm đó. Ngược lại, không dùng dung sai tùy tiện để bỏ qua chênh lệch nghiệp vụ có ý nghĩa.

## 5. Precision và scale

### 5.1. Định nghĩa

Với thiết kế decimal thông thường trong bài:

- **Precision p:** tổng số chữ số thập phân cho phép.
- **Scale s:** số chữ số sau dấu thập phân.
- Phần nguyên có tối đa `p - s` chữ số theo kiểu đang xét.

Ví dụ `DECIMAL(12, 2)` có 10 chữ số phần nguyên và 2 chữ số phần lẻ. Giá trị dương lớn nhất trong mô hình đó là:

```text
9.999.999.999,99
```

Dấu âm và dấu thập phân không được đếm như chữ số của precision. Cần kiểm tra giới hạn và các trường hợp kiểu đặc biệt của engine khi triển khai.

### 5.2. Chọn theo phép tính, không chỉ theo dữ liệu một dòng

Nếu đơn giá có 2 chữ số phần lẻ và số lượng là số nguyên, tích có thể cần thêm chữ số phần nguyên. Nếu tổng một triệu dòng, miền tổng còn lớn hơn.

Phép chia hoặc nhân hai decimal cũng có thể tạo scale/precision kết quả khác nhau theo engine. Không mặc định kết quả có cùng kiểu với cột đầu vào. Cần xem quy tắc tính kiểu, giá trị biên và cách cast đích.

### 5.3. Không đi qua float rồi mới “sửa” bằng decimal

Một pipeline đọc chuỗi `'123456789012345.67'` qua kiểu số thực có thể đã mất một phần giá trị. Chuyển số thực đó sang decimal sau đó chỉ biểu diễn lại giá trị đã bị làm tròn.

Nếu yêu cầu chính xác, parse trực tiếp biểu diễn nguồn vào kiểu thích hợp và kiểm tra lỗi. Với JSON, phải biết parser có giữ decimal hoặc số nguyên lớn không; định dạng văn bản không tự bảo đảm runtime giữ chính xác.

### 5.4. Lỗi parse và lỗi tràn cần được nhìn thấy

Không thay mọi số không hợp lệ bằng 0 để pipeline tiếp tục. Có thể cách ly, chặn phạm vi hoặc cung cấp trạng thái thiếu theo chính sách, nhưng cần metric và ảnh hưởng rõ.

Một hàm cast an toàn trả null khi lỗi có thể giúp phát hiện, nhưng nếu sau đó `COALESCE(..., 0)` thì dấu hiệu lỗi lại bị che. Cần tách null gốc, parse thất bại và giá trị 0 hợp lệ.

## 6. Thiết kế làm tròn

### 6.1. Cần quy định cả cách và thời điểm

- Làm tròn từng dòng hay sau khi tổng?
- Làm tròn để lưu, để hiển thị hay để quyết định nghiệp vụ?
- Dùng bao nhiêu chữ số?
- Giá trị đúng điểm giữa được xử lý theo quy tắc nào?
- Có quy tắc phần dư khi phân bổ không?

Giữ nhiều chữ số trong lớp tính toán có thể hữu ích, nhưng cột công bố cần nghĩa rõ. Không để mỗi dashboard tự làm tròn theo cách khác mà vẫn được coi là cùng chỉ số chuẩn.

### 6.2. Ví dụ điểm giữa

Với giá trị thập phân chính xác 2,345 làm tròn tới 2 chữ số:

| Quy tắc đã chọn | Kết quả |
|---|---:|
| Gần nhất, điểm giữa ra xa 0 | 2,35 |
| Gần nhất, điểm giữa về chữ số chẵn | 2,34 |

Với -2,345, các kết quả tương ứng là -2,35 và -2,34. Tên hàm `ROUND` không đủ để biết mọi engine/kiểu số dùng cùng quy tắc; cần kiểm chứng đặc biệt giá trị âm và điểm giữa.

### 6.3. Phân bổ và phần dư

Giả sử cần chia 100,00 đơn vị thành ba phần bằng nhau, mỗi phần được lưu 2 chữ số. Nếu mỗi phần là 33,33 thì tổng chỉ 99,99.

Cần chính sách phân bổ 0,01 còn lại, chẳng hạn theo một quy tắc phần dư và tie-break được chấp nhận, để tổng khớp khi yêu cầu là phân bổ toàn bộ. Không tự gán ngẫu nhiên cho một thành viên hoặc giả định phép chia có thể biểu diễn chính xác ở 2 chữ số.

Chính sách phải được phiên bản hóa nếu ảnh hưởng kết quả lịch sử. Thay nó là thay logic nghiệp vụ, không chỉ đổi định dạng hiển thị.

## 7. Số lớn qua JSON và các hệ thống trung gian

### 7.1. Khả năng parser là một phần hợp đồng

JSON biểu diễn số bằng văn bản nhưng không ép mọi runtime dùng cùng miền và độ chính xác. Nhiều môi trường dùng số thực nhị phân mặc định có thể không giữ chính xác mọi số nguyên lớn.

Với kiểu nhị phân 64-bit dùng quy ước số phổ biến của nhiều runtime, giới hạn số nguyên an toàn thường được quan tâm là `2^53 - 1 = 9.007.199.254.740.991`. Những môi trường có kiểu số nguyên lớn hoặc parser decimal có khả năng khác; phải kiểm tra đường đi thật.

### 7.2. Chọn biểu diễn trao đổi có chủ đích

Nếu một trường là định danh số rất lớn, chuỗi có hợp đồng rõ có thể tránh việc công cụ trung gian tự làm tròn. Nếu là đại lượng cần tính toán, có thể dùng định dạng/schema hoặc parser giữ kiểu chính xác phù hợp.

Ví dụ hợp đồng trao đổi có thể quy định:

```json
{
  "order_id": "9007199254740993",
  "amount_decimal": "123456789012345.67",
  "amount_unit": "training-unit"
}
```

Hai trường được đặt trong chuỗi là lựa chọn minh họa của hợp đồng, không có nghĩa mọi hệ thống phải lưu số như chuỗi vĩnh viễn. Lớp tiếp nhận cần parse amount vào kiểu chính xác, còn `order_id` vẫn là định danh.

Không được để consumer đoán kiểu từ hình thức của một giá trị. Tên, schema và tài liệu cần nêu cách diễn giải.

## 8. Ngày lịch, giờ địa phương và instant

| Khái niệm | Ví dụ | Nghĩa |
|---|---|---|
| Ngày lịch | `2026-05-01` | Một ngày theo lịch, chưa có giờ/múi giờ |
| Giờ trong ngày | `08:30:00` | Giờ trên đồng hồ, chưa có ngày |
| Ngày giờ địa phương | `2026-05-01 08:30:00` | Cần ngữ cảnh múi giờ/độ lệch để thành instant |
| Instant | `2026-05-01T01:30:00Z` | Một thời điểm trên dòng thời gian |
| Cùng instant với độ lệch | `2026-05-01T08:30:00+07:00` | Cùng thời điểm với dòng trên |

Một ngày sinh hoặc ngày kỳ báo cáo không nên tự bị đổi qua múi giờ như một instant nếu nghiệp vụ chỉ định nghĩa ngày lịch.

Một thời điểm giao dịch cần giữ đủ thông tin để không bị diễn giải theo múi giờ mặc định của máy chạy. Có thể chuẩn hóa instant theo UTC và giữ tên múi giờ/biểu diễn nguồn khi cần truy vết theo chính sách.

### 8.1. Độ lệch khác tên múi giờ

`+07:00` biểu diễn độ lệch tại thời điểm đó. Tên như `Asia/Ho_Chi_Minh` hoặc một tên khu vực khác biểu diễn quy tắc theo thời gian của khu vực trong cơ sở dữ liệu múi giờ.

Ở nơi có đổi giờ theo mùa, một giờ địa phương có thể không tồn tại hoặc xuất hiện hai lần. Nếu nguồn không có thông tin phân biệt cần thiết, phải có chính sách và bằng chứng; không để engine tự chọn rồi coi đó là thời điểm chắc chắn đúng.

### 8.2. Kiểu timestamp khác theo engine

Một tên `TIMESTAMP` không đảm bảo cùng nghĩa trên mọi nền tảng. Cần xác định nó giữ instant hay các thành phần giờ địa phương, độ chính xác bao nhiêu và các phép cast dùng múi giờ phiên như thế nào.

Trong PostgreSQL, `TIMESTAMPTZ` biểu diễn instant nhưng không giữ nguyên tên múi giờ gốc; `TIMESTAMP WITHOUT TIME ZONE` giữ ngày giờ không có múi giờ. Những nền tảng khác phải được kiểm tra riêng, không suy từ cùng tên gọi.

### 8.3. Độ chính xác thời gian

Giây, mili giây, micro giây hoặc độ phân giải khác ảnh hưởng khả năng phân biệt sự kiện. Chuyển từ nguồn chính xác hơn sang kiểu thô hơn có thể làm hai thời điểm thành bằng nhau.

Không dùng timestamp làm khóa phiên bản chỉ vì trong mẫu chưa thấy trùng. Nếu thứ tự nguồn quan trọng, cần định danh hoặc thứ tự thay đổi phù hợp ngoài thời gian khi nguồn cung cấp.

## 9. Epoch, đơn vị và mốc thời gian

### 9.1. Một số nguyên chưa nói đủ

Epoch là cách biểu diễn thời gian bằng số đơn vị từ một mốc tham chiếu theo quy ước. Hợp đồng phải ghi:

- Mốc tham chiếu.
- Đơn vị: giây, mili giây, micro giây hoặc loại khác.
- Cách diễn giải và miền hợp lệ.
- Kiểu số/độ chính xác.

Không suy đơn vị chỉ bằng độ dài chuỗi như một bảo đảm duy nhất. Giá trị lịch sử, âm hoặc miền khác có thể làm quy tắc đoán sai.

### 9.2. Chuyển đơn vị có thể mất chính xác

Chia số mili giây cho 1.000 bằng số nguyên có thể bỏ phần lẻ; chuyển số micro giây lớn qua float có thể mất những đơn vị nhỏ. Cần chọn kiểu và thứ tự phép toán phù hợp engine.

Đối chiếu ít nhất những thời điểm biết trước và giá trị có phần giây lẻ. Nếu mọi ví dụ thử đều đúng đầu giây, một lỗi mất mili giây có thể không bị phát hiện.

### 9.3. Giữ các mốc theo nghĩa riêng

`event_at`, `source_committed_at`, `ingested_at` và `published_at` phục vụ những câu hỏi khác nhau. Không thay event time bằng giờ replay chỉ để bản ghi trông mới.

Nếu đo độ trễ giữa các đồng hồ, cần xem độ tin cậy và khả năng lệch. Chênh âm cần điều tra parse, múi giờ, đồng hồ hoặc định nghĩa trường trước khi đổi thành trị tuyệt đối.

## 10. Thời lượng và khoảng lịch

Một tháng không phải số giây cố định. Một ngày lịch trong khu vực có đổi giờ không luôn là 24 giờ trôi qua. Cần chọn đúng khái niệm:

- Tính thời gian xử lý: hiệu giữa hai instant theo đơn vị thời lượng.
- Lấy một ngày nghiệp vụ: xác định hai ranh giới ngày trong múi giờ được quy định.
- Tính kỳ tháng: dùng lịch và chính sách cuối tháng.
- Tính giờ làm việc: cần lịch phiên làm việc và ngày nghỉ.

Khoảng `[start, end)` giúp các kỳ tiếp giáp không đếm trùng mốc chung. Không lấy “đến 23:59:59” làm hết ngày khi dữ liệu có phần giây lẻ.

Kiểu interval và phép toán lịch có hành vi cụ thể theo engine. Cần ghi ý nghĩa mong muốn và thử những ngày cuối tháng, năm nhuận hoặc đổi giờ liên quan tới sản phẩm.

## 11. Null, trường vắng và giá trị mặc định

| Biểu diễn | Có thể mang nghĩa | Cần tránh |
|---|---|---|
| Null | Chưa biết, không áp dụng hoặc thiếu theo hợp đồng | Tự coi là 0 |
| Trường vắng trong thông điệp | Không được gửi hoặc không thay đổi trong partial update | Tự coi là yêu cầu xóa giá trị |
| Chuỗi rỗng | Có mặt nhưng không có ký tự, hoặc lỗi theo nguồn | Đồng nhất với null ngoài quy tắc |
| Số 0 | Giá trị hợp lệ hoặc mã đặc biệt đã định nghĩa | Dùng che lỗi parse |
| Ngày mặc định | Chỉ có nghĩa nếu hợp đồng quy định | Gán ngày hiện tại/1970 để tránh null |

Boolean cũng cần hợp đồng. Chuỗi `'false'`, số 0, chuỗi rỗng và null không tự được mọi ngôn ngữ/parser diễn giải giống nhau. Không áp quy tắc truthy của ngôn ngữ như thể đó là định nghĩa trạng thái nguồn.

Giữ cờ lỗi hoặc trạng thái parse khi cần để phân biệt dữ liệu thật thiếu với chuyển đổi thất bại. Những khác biệt này ảnh hưởng chất lượng và điều kiện công bố.

## 12. Thiết kế đường đi kiểu dữ liệu

### 12.1. Một ma trận mapping

| Trường | Nguồn | Lớp chuẩn hóa | Giao diện công bố | Kiểm chứng |
|---|---|---|---|---|
| `order_id` | Chuỗi định danh | Chuỗi giữ namespace/quy tắc | Chuỗi hoặc khóa thay thế có provenance | Số 0 đầu, số lớn, phân biệt mã |
| `amount` | Chuỗi hoặc kiểu nguồn chính xác | Decimal theo miền/đơn vị | Decimal và đơn vị rõ | Điểm giữa, tràn, âm/null theo quy tắc |
| `quantity` | Miền số lượng nguồn | Số nguyên hoặc kiểu đo phù hợp | Kiểu và đơn vị công bố | Giá trị biên, phép nhân/tổng |
| `event_at` | Chuỗi có độ lệch hoặc epoch có đơn vị | Instant chuẩn hóa | Instant; ngày nghiệp vụ dẫn xuất nếu cần | Múi giờ, phần giây, mốc ngày |
| `business_date` | Nguồn hoặc quy tắc lịch | Ngày lịch theo định nghĩa | Date | Không bị đổi ngày do phiên |

Đây là mẫu để điền theo hệ thống thực, không phải cấu hình cố định. Một số nguồn có số lượng phân số nên không thể dùng integer chỉ vì tên cột là quantity.

### 12.2. Đặt kiểm tra ở ranh giới chuyển đổi

Kiểm tra sau parse và sau ghi/đọc qua tệp, connector hoặc bảng. Một giá trị đúng trong bộ nhớ nhưng sai khi xuất JSON chưa đáp ứng hợp đồng đầu cuối.

Đối chiếu cần dùng những giá trị có khả năng bộc lộ lỗi: mã có 0 đầu, số nguyên lớn, decimal sát giới hạn, null, Unicode, timestamp có offset và phần giây.

### 12.3. Không ép mọi lỗi vào một giá trị hợp lệ

Khi lỗi kiểu hoặc miền, hành vi có thể là chặn phạm vi, cách ly hoặc đưa vào giao diện có trạng thái tạm theo chính sách. Dù chọn gì, cần biết số lượng, nguyên nhân và tác động tới tính đầy đủ.

Không để pipeline xanh bằng cách thay lỗi thành 0/null rồi mất dấu. Một kiểm tra chỉ nhìn “không có lỗi thực thi” không phát hiện được sự thay thế âm thầm đó.

## 13. Triển khai và thay đổi với DataOps

Spark, engine SQL, adapter dbt và thư viện đọc/ghi có thể có các giới hạn precision, timestamp và cast khác nhau. Cần kiểm tra phiên bản và cấu hình dùng thật, không chỉ một sơ đồ kiểu trên giấy.

Khi đổi kiểu, scale hoặc biểu diễn thời gian, đánh giá bảng downstream, chỉ số, join, phân vùng và API. Tăng scale có thể làm tổng khác nếu trước đây đã làm tròn từng dòng; đổi timestamp có thể làm ngày nghiệp vụ đổi nếu xử lý sai.

Phiên bản hóa schema, mapping, quy tắc làm tròn, đơn vị và cấu hình thời gian. Lineage giúp tìm nơi chịu ảnh hưởng; metadata lần chạy và snapshot giúp đối chiếu trước/sau trong cùng phạm vi.

Nếu dữ liệu đã mất chính xác trước khi tới lớp hiện tại, đổi kiểu đích rộng hơn không tự khôi phục. Cần nguồn còn đủ hoặc ghi giới hạn của dữ liệu đã có.

## 14. Bài tập thiết kế kiểu

### 14.1. Đề bài

Một nguồn gửi bản ghi giả định:

```json
{
  "order_id": "0017",
  "amount": "123456789012345.67",
  "quantity": "3",
  "occurred_at": "2026-05-01T00:10:00+07:00",
  "duration_ms": "1500"
}
```

Yêu cầu: giữ đúng mã đơn, amount cần chính xác thập phân tới 2 chữ số, quantity là số nguyên dương theo hợp đồng này, occurred_at là instant, duration_ms là thời lượng mili giây. Amount dùng đơn vị giả định đã được nguồn xác nhận; không cần quy đổi loại tiền trong bài.

Hãy:

1. Chọn kiểu logic cho từng trường và nêu thông tin cần giữ.
2. `DECIMAL(12,2)` có chứa được amount không? Nếu dùng `DECIMAL(18,2)`, có đủ phần nguyên cho giá trị này không?
3. Vì sao parse amount qua float rồi cast decimal không được coi là bảo đảm chính xác?
4. Chuyển occurred_at sang UTC và xác định ngày UTC.
5. Duration là bao nhiêu giây và có thể giữ phần lẻ thế nào?
6. Nếu chia 100,00 thành ba phần lưu 2 chữ số, vấn đề phần dư là gì?
7. Nêu ít nhất năm giá trị biên hoặc phép thử round-trip bổ sung.

### 14.2. Phần tự đối chiếu

**Câu 1:** `order_id` là chuỗi định danh giữ `0017` cùng namespace; amount parse trực tiếp vào decimal đủ miền; quantity parse vào integer đủ miền và kiểm tra dương; occurred_at giữ instant với quy ước chuẩn hóa; duration giữ số nguyên mili giây hoặc một kiểu thời lượng có đơn vị tương ứng. Có thể giữ biểu diễn nguồn theo nhu cầu truy vết và chính sách.

**Câu 2:** Amount có 15 chữ số phần nguyên và 2 phần lẻ, tổng 17 chữ số. `DECIMAL(12,2)` chỉ có 10 chữ số phần nguyên nên không đủ. `DECIMAL(18,2)` có 16 chữ số phần nguyên nên chứa được giá trị cụ thể này. Điều đó chưa chứng minh đủ cho mọi phép nhân/tổng của workload; cần ước lượng miền kết quả riêng.

**Câu 3:** Giá trị có thể đã bị làm tròn khi parse qua float. Cast sau đó không khôi phục chữ số đã mất. Cần parser và đường truyền giữ chính xác ngay từ đầu.

**Câu 4:** `2026-05-01T00:10:00+07:00` tương ứng **`2026-04-30T17:10:00Z`**. Ngày UTC là 30/04, ngày địa phương đầu vào là 01/05. Phải chọn ngày theo nhu cầu nghiệp vụ, không coi hai ngày là lỗi mâu thuẫn.

**Câu 5:** 1.500 mili giây bằng **1,5 giây**. Tránh phép chia số nguyên làm mất 0,5; có thể giữ đơn vị mili giây chính xác hoặc chuyển bằng kiểu thập phân phù hợp.

**Câu 6:** Ba phần 33,33 chỉ cộng thành 99,99; còn 0,01. Cần quy tắc phần dư và tie-break được chấp nhận để tổng khớp nếu yêu cầu phân bổ toàn bộ. Không tự thay quy tắc theo thứ tự dòng ngẫu nhiên.

**Câu 7:** Mã `17` so với `0017`; số nguyên lớn qua JSON; amount sát giới hạn, giá trị âm theo chính sách, điểm giữa và null; Unicode; timestamp đúng mốc ngày và có phần giây; epoch sai đơn vị; trường vắng trong partial update; lỗi parse không bị biến thành 0. Chọn ít nhất năm có liên quan và giá trị kỳ vọng rõ.

## 15. Câu hỏi tự kiểm tra

- Khi nào một số nguyên nên được giữ thành chuỗi định danh?
- Precision và scale của kết quả biểu thức có thể khác cột nguồn như thế nào?
- Vì sao chính sách làm tròn cần nói cả thời điểm chứ không chỉ số chữ số?
- Một kiểu timestamp giữ instant có tự giữ tên múi giờ gốc không?
- Cùng timestamp qua hai engine có thể mất thông tin ở những ranh giới nào?
- Khi dữ liệu đã bị làm tròn sai ở lớp trước, cần bằng chứng và nguồn nào để sửa đúng?

Thiết kế kiểu dữ liệu đúng cần bảo toàn nghĩa cùng giá trị qua mọi ranh giới. Khi miền số, độ chính xác, đơn vị và thời gian được ghi thành hợp đồng có kiểm chứng, nhóm có thể biến đổi và trao đổi dữ liệu mà không tạo sai số hoặc lệch thời điểm âm thầm.