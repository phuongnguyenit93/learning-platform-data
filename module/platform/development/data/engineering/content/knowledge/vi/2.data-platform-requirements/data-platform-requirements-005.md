# Thiết lập SLI, SLO và tiêu chí nghiệm thu pipeline

Một pipeline hoàn tất mà không báo lỗi chưa chắc đã cung cấp dữ liệu sử dụng được. Bảng đích có thể thiếu một khoảng dữ liệu, cập nhật quá muộn hoặc chứa kết quả sai do join nhân bản. Muốn biết pipeline có đáp ứng nhu cầu hay không, nhóm cần xác định điều kiện phục vụ, cách đo và bằng chứng nghiệm thu trước khi vận hành chính thức.

Trong Data Engineering, các điều kiện này áp dụng cho pipeline theo lô, vi lô và luồng liên tục; cho kho dữ liệu lẫn lakehouse. dbt có thể hỗ trợ kiểm thử mô hình biến đổi; Spark có thể cung cấp số đo xử lý; bộ điều phối có thể ghi nhận lần chạy. Để đánh giá đầu cuối, cần nối các bằng chứng đó với dữ liệu công bố và nhu cầu người sử dụng bằng một quy trình DataOps rõ ràng.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt SLI, SLO, SLA và tiêu chí nghiệm thu.
- Định nghĩa một SLI với ranh giới, mẫu số, phép đo và quy tắc xử lý ngoại lệ rõ ràng.
- Thiết lập SLO gắn với độ mới, tính đầy đủ, chất lượng và thời điểm phục vụ.
- Tính ngân sách lỗi cho một chỉ số theo tỷ lệ, đồng thời hiểu giới hạn của phép tính.
- Xây tiêu chí nghiệm thu có ngưỡng đạt, dữ liệu thử và bằng chứng.
- Tránh các chỉ số khiến hệ thống có vẻ tốt hơn bằng cách bỏ qua dữ liệu lỗi hoặc các lần đo bị thiếu.

## 2. Phân biệt bốn khái niệm

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| SLI — Service Level Indicator | Số đo phản ánh mức phục vụ thực tế | Tỷ lệ lần đánh giá mà bảng cập nhật không quá 3 phút và đạt kiểm tra bắt buộc |
| SLO — Service Level Objective | Mục tiêu cho SLI trong khoảng đánh giá | SLI trên đạt ít nhất 99,9% trong mỗi kỳ 30 ngày đã định nghĩa |
| SLA — Service Level Agreement | Thỏa thuận mức dịch vụ và trách nhiệm hoặc hệ quả được các bên thống nhất | Thỏa thuận cung cấp dịch vụ dữ liệu giữa các bên có quy định cụ thể |
| Tiêu chí nghiệm thu | Điều kiện và bằng chứng để chấp nhận một phiên bản hoặc hạng mục bàn giao | Trong bộ thử đã thống nhất, chạy lại cùng phạm vi không tạo đơn trùng và số liệu đối soát khớp |

Không phải mọi SLO nội bộ đều là SLA. Một mục tiêu kỹ thuật không tự tạo ra cam kết với bên ngoài. Tương tự, đạt nghiệm thu trong một kỳ thử không có nghĩa pipeline sẽ luôn đạt SLO trong sản xuất.

SLI trả lời “đang phục vụ như thế nào?”, SLO trả lời “mức phục vụ cần đạt là gì?”, còn nghiệm thu trả lời “đã có đủ bằng chứng để chấp nhận phiên bản này trong phạm vi đã thỏa thuận chưa?”.

## 3. Bắt đầu từ điều kiện người dùng thực sự cần

Giả sử bộ phận vận hành cần dữ liệu đơn hàng để phân công xử lý. Yêu cầu ban đầu là “pipeline phải ổn định”. Data Engineer cần làm rõ:

1. Bảng nào hoặc giao diện nào là đầu ra được sử dụng?
2. Người dùng cần đọc lúc nào và với độ mới bao nhiêu?
3. Dữ liệu nào bắt buộc phải đầy đủ trước khi sử dụng?
4. Những quy tắc chất lượng nào phải chặn công bố khi vi phạm?
5. Có được cung cấp kết quả tạm thời hoặc phiên bản gần nhất không?
6. Khi đầu ra không đạt, ai được thông báo và phải hành động thế nào?
7. Nguồn và dịch vụ phụ thuộc được tính vào phạm vi đánh giá ra sao?

Ví dụ, “bảng đọc được” là điều kiện quá yếu nếu người dùng cần dữ liệu mới. “Dữ liệu mới” cũng chưa đủ nếu một số khách hàng bị bỏ sót. Cần chọn tập điều kiện vừa liên quan tới công việc, vừa có thể đo và hành động khi không đạt.

```mermaid
flowchart LR
    A[Nhu cầu sử dụng] --> B[Điều kiện phục vụ]
    B --> C[Định nghĩa SLI]
    C --> D[Chọn SLO]
    D --> E[Thiết kế kiểm soát]
    E --> F[Nghiệm thu và vận hành]
    F -. phản hồi .-> B
```

Không cần biến mọi metric thành SLO. Thời gian CPU, số lần thử lại hay số tệp nhỏ có thể rất hữu ích cho điều tra, nhưng không phải tất cả đều phản ánh trực tiếp mức phục vụ người dùng.

## 4. Một định nghĩa SLI đầy đủ cần có gì?

### 4.1. Mô tả ranh giới và đối tượng

Một SLI phải nêu rõ đang đo pipeline, bảng phục vụ, tập dữ liệu hay giao diện truy vấn nào. Nếu đo độ trễ, cần xác định điểm bắt đầu và kết thúc.

Ví dụ:

> Độ trễ từ thời điểm giao dịch được nguồn xác nhận đến thời điểm thay đổi tương ứng được đọc qua bảng phục vụ đã công bố.

Phát biểu này khác thời gian chạy Spark, thời gian chạy mô hình dbt hoặc thời gian task trong bộ điều phối. Các số đo nội bộ giúp giải thích nguyên nhân, nhưng không thay thế số đo đầu cuối.

### 4.2. Chọn đơn vị đánh giá và mẫu số

Các lựa chọn thường gặp:

- **Theo lần chạy hoặc kỳ dữ liệu:** phù hợp khi mỗi lô là một đơn vị phục vụ có nghĩa.
- **Theo yêu cầu truy cập:** phản ánh tỷ lệ yêu cầu được phục vụ theo điều kiện.
- **Theo bản ghi hoặc sự kiện:** phù hợp với độ trễ hoặc tính hợp lệ của từng đối tượng.
- **Theo lần đánh giá cố định:** kiểm tra trạng thái sản phẩm ở những mốc thời gian đã xác định.

Mỗi lựa chọn trả lời một câu hỏi khác nhau. Một triệu bản ghi đúng trong một lô không tự tương đương một triệu lần phục vụ độc lập. Ngược lại, đếm mỗi lô như nhau có thể không phản ánh rằng một lô lớn ảnh hưởng nhiều người dùng hơn.

Mẫu số phải đại diện cho nhu cầu cần phục vụ. Nếu chỉ đếm các bản ghi đã tới bảng đích, những bản ghi bị mất hoàn toàn có thể không xuất hiện trong phép đo. Muốn đo đầy đủ cần tham chiếu nguồn, manifest hoặc một cơ chế xác định tập kỳ vọng.

### 4.3. Định nghĩa thế nào là đạt

Ví dụ với SLI theo lần đánh giá:

```text
Một lần đánh giá đạt khi đồng thời:
- Đọc được đầu ra đã công bố.
- Đầu ra đạt điều kiện độ mới đã thống nhất.
- Các kiểm tra bắt buộc cho phạm vi công bố đã đạt.
```

Tỷ lệ đạt:

```text
SLI = số lần đánh giá đạt / tổng số lần đánh giá thuộc phạm vi
```

Một lần vi phạm cả độ mới và chất lượng chỉ tính là một lần không đạt trong SLI tổng hợp này. Nên lưu riêng từng nguyên nhân để điều tra. Không cộng chồng các loại lỗi rồi coi tổng đó là số lần đánh giá khác nhau.

### 4.4. Ghi rõ cửa sổ và quy tắc dữ liệu đo

Cần xác định:

- Cửa sổ cố định theo lịch hay cửa sổ trượt.
- Múi giờ và thời điểm bắt đầu/kết thúc.
- Tần suất đánh giá và nguồn số liệu.
- Cách xử lý lần đo thiếu, bản ghi chưa hoàn tất và dữ liệu đo đến trễ.
- Ngoại lệ được thống nhất trước, cùng cách công bố ngoại lệ.
- Chủ sở hữu định nghĩa và người xử lý khi chỉ số không đạt.

Không nên tự động coi một lần đo bị thiếu là thành công. Có thể quy định là không đạt, là chưa biết cần điều tra hoặc dùng bằng chứng thay thế hợp lệ. Bất kỳ cách nào cũng phải thể hiện rõ số lần không xác định; không được làm đẹp tỷ lệ bằng cách âm thầm loại chúng khỏi mẫu số.

## 5. Những SLI hữu ích cho pipeline dữ liệu

### 5.1. Độ trễ đầu cuối

Một SLI có thể là tỷ lệ sự kiện được công bố trong 3 phút kể từ thời điểm nguồn xác nhận. Một cách khác là phân vị độ trễ như P95 hoặc P99.

Các điểm cần kiểm soát:

- Hai mốc thời gian có cùng quy ước và đồng hồ đủ tin cậy không?
- Làm sao nhận diện cùng một sự kiện ở nguồn và đích?
- Các sự kiện chưa tới đích được xử lý trong phép đo như thế nào?
- Dữ liệu thử có đại diện cho tải cao điểm và kích thước lớn không?

Nếu chỉ tính P95 trên các sự kiện đã hoàn tất, những sự kiện bị kẹt lâu có thể chưa xuất hiện trong thống kê. Cần theo dõi thêm phần việc chưa xử lý hoặc dùng phép đo theo hạn phục vụ có tập kỳ vọng rõ ràng.

### 5.2. Độ mới của dữ liệu

Độ mới có thể dựa trên tiến độ nguồn đã được áp dụng hoặc một mốc dữ liệu hoàn tất được xác nhận. Ví dụ, nền tảng chứng minh đã xử lý mọi thay đổi tới vị trí nguồn tương ứng một thời điểm chốt.

Không nên chỉ lấy `MAX(event_time)` trong bảng rồi kết luận đủ mới. Một bản ghi mới có thể cùng tồn tại với khoảng dữ liệu bị thiếu. Một timestamp sai từ đồng hồ nguồn còn có thể làm bảng có vẻ tiến tới tương lai.

Nguồn không phát sinh dữ liệu cũng cần được phân biệt với pipeline bị dừng. Heartbeat hoặc tín hiệu tiến độ có thể chứng minh nguồn và đường thu thập vẫn hoạt động. Cơ chế cụ thể cần phù hợp nguồn; không thể chỉ dùng “thời điểm bản ghi nghiệp vụ cuối cùng” cho mọi trường hợp.

### 5.3. Tính đầy đủ

Một SLI đơn giản trong phạm vi đã chốt:

```text
Độ đầy đủ theo khóa
= số khóa kỳ vọng đã có và hợp lệ ở đích
  / tổng số khóa kỳ vọng theo tham chiếu nguồn
```

Nguồn và đích phải cùng phạm vi, cùng thời điểm chốt và cùng định nghĩa. Đối chiếu tổng số dòng không phát hiện được mọi trường hợp: thiếu một khóa và thừa một khóa khác có thể giữ nguyên tổng đếm.

Với dữ liệu cập nhật, có đúng khóa nhưng sai phiên bản vẫn chưa đủ. Cần kiểm tra tiến độ thay đổi hoặc phiên bản yêu cầu. Không nên công bố “đầy đủ 100%” chỉ từ một phép so số dòng mà bỏ qua những giới hạn đó.

### 5.4. Chất lượng bắt buộc

Các quy tắc có thể gồm khóa không rỗng, tính duy nhất ở mức chi tiết công bố, giá trị thuộc miền hợp lệ và đối soát tổng tiền trong cùng đơn vị.

Một số quy tắc nên chặn công bố, như trùng khóa ở bảng một dòng/đơn hàng. Một số có thể chỉ cảnh báo, như thay đổi phân bố cần điều tra. Mức độ nghiêm trọng phải gắn với tác động và được thống nhất; không phải mọi bất thường đều là sự cố.

Nếu cách ly bản ghi lỗi, số liệu chất lượng cần thể hiện cả số bị cách ly. Chỉ tính tỷ lệ hợp lệ trên phần dữ liệu còn lại sẽ che mất phần đã bị loại.

### 5.5. Hoàn tất đúng hạn với batch

Ví dụ:

> Một ngày được tính đạt khi bảng của ngày trước đã đủ phạm vi nguồn, đạt kiểm tra bắt buộc và được công bố trước 08:00 theo múi giờ Asia/Ho_Chi_Minh.

Đơn vị đánh giá là một ngày dữ liệu, không phải mỗi lần thử lại. Nếu lô chạy ba lần rồi thành công trước 08:00, ngày đó có thể vẫn đạt theo SLI phục vụ. Số lần thử lại được giữ làm metric vận hành riêng.

Ngược lại, lần chạy đầu tiên thành công nhưng dữ liệu sai và chỉ sửa xong sau 08:00 không được tính đạt nếu yêu cầu là dữ liệu hợp lệ trước giờ đó.

## 6. Thiết lập SLO phù hợp và có khả năng đo

### 6.1. Chọn mục tiêu từ nhu cầu và bằng chứng

Mục tiêu cần cân đối nhu cầu sử dụng, hậu quả khi vi phạm, đặc tính nguồn, năng lực vận hành và chi phí. Có thể bắt đầu bằng đo hiện trạng để biết khoảng cách tới nhu cầu, nhưng không lấy hiệu năng hiện tại làm mục tiêu một cách máy móc.

Nếu người dùng cần dữ liệu trong 3 phút còn hiện trạng là 15 phút, nhóm phải làm rõ khoảng cách và kế hoạch. Nếu người dùng chỉ cần mỗi ngày, đặt mục tiêu cập nhật theo giây có thể tạo chi phí không cần thiết.

SLO 100% trong một khoảng dài để lại không có dư địa cho bất kỳ lần không đạt nào theo phép đo. Nếu đặt như vậy, cần hiểu hệ quả về năng lực và vận hành. Điều kiện bất biến về tính đúng, chẳng hạn “không công bố khóa trùng trong bảng một dòng/đơn”, có thể được thiết kế thành cổng kiểm soát riêng, thay vì cố biểu diễn mọi yêu cầu bằng một tỷ lệ SLO chung.

### 6.2. Cỡ mẫu quyết định độ phân giải

Một pipeline ngày có 30 kỳ phục vụ trong 30 ngày. Một lần không đạt làm tỷ lệ giảm xuống `29/30 ≈ 96,67%`. Trong cửa sổ đó, mục tiêu 99% hoặc 99,9% đều đòi hỏi cả 30 ngày đạt. Chênh lệch giữa hai mục tiêu chưa tạo khác biệt thực tế với mẫu số này.

Có thể chọn cửa sổ dài hơn hoặc kết hợp chỉ số khác nếu phù hợp, nhưng không nên tăng mẫu số bằng những lần kiểm tra lặp lại để tạo cảm giác có nhiều kỳ phục vụ độc lập hơn. Nếu mỗi ngày chỉ cần một báo cáo trước 08:00, chỉ số phải giữ được ý nghĩa đó.

### 6.3. Một sản phẩm có thể cần nhiều SLO

Một SLO về độ trễ không thay thế SLO về tính đầy đủ. Nếu chỉ dùng một chỉ số tổng hợp, các nguyên nhân khác nhau có thể khó quan sát. Một cách thực tế là giữ các chỉ số riêng để điều tra và một điều kiện tổng hợp khi cần thể hiện “sẵn sàng sử dụng”.

Không cộng hoặc lấy trung bình các tỷ lệ có mẫu số và ý nghĩa khác nhau rồi gọi là “SLO tổng”. Một tỷ lệ chất lượng cao không bù cho việc đầu ra hoàn toàn không truy cập được.

## 7. Ngân sách lỗi và phản ứng khi có vi phạm

### 7.1. Công thức cho SLI theo tỷ lệ

Với mục tiêu `S` biểu diễn dưới dạng số từ 0 đến 1 và `N` đơn vị đánh giá:

```text
Ngân sách lỗi theo số đơn vị = (1 - S) × N
```

Giả sử kỳ 30 ngày có đúng 43.200 lần đánh giá mỗi phút, không có ngoại lệ và mẫu số được giữ đầy đủ. SLO là 99,9%:

```text
Ngân sách theo công thức = (1 - 0,999) × 43.200
                         = 43,2 lần đánh giá
```

Vì số lần không đạt là số nguyên, tối đa **43 lần** không đạt vẫn đạt mục tiêu; **44 lần** sẽ vi phạm. Không làm tròn lên 44.

Nếu có 36 lần không đạt:

```text
SLI = (43.200 - 36) / 43.200 × 100%
    ≈ 99,9167%

Tỷ lệ ngân sách lỗi đã dùng = 36 / 43,2 × 100%
                            ≈ 83,33%
```

Số lần đánh giá theo phút không tự chứng minh tổng thời gian gián đoạn liên tục. Nếu muốn đo thời gian, phải xác định cách quy các quan sát thành khoảng thời gian và giới hạn của cách lấy mẫu.

### 7.2. Tốc độ tiêu hao giúp nhận biết sự cố đang phát triển

Nếu mục tiêu cho phép tỷ lệ không đạt 0,1% nhưng một khoảng gần đây quan sát được 0,6%, tỷ lệ tiêu hao tương đối là:

```text
0,6% / 0,1% = 6 lần mức cho phép dài hạn
```

Đây là tỷ số theo tốc độ, không có nghĩa toàn bộ ngân sách đã hết. Cần biết khoảng quan sát, số mẫu và ngân sách còn lại. Các cửa sổ ngắn giúp phát hiện nhanh nhưng dễ nhiễu; cửa sổ dài ổn định hơn nhưng có thể phản ứng chậm.

Ngưỡng cảnh báo nên gắn với hành động và mức tác động. Nếu mọi biến động đều đánh thức người vận hành, cảnh báo sẽ khó có giá trị.

### 7.3. Thống nhất hành động trước khi hết ngân sách

Chính sách có thể gồm ưu tiên sửa lỗi, tăng quan sát, hạn chế thay đổi rủi ro cao hoặc kiểm chứng thêm trước triển khai. Ai quyết định và điều kiện áp dụng cần được ghi trước.

Ngân sách lỗi giúp quản lý độ tin cậy, không cho phép cố ý công bố dữ liệu sai hoặc bỏ qua điều kiện bắt buộc. Những lỗi nghiêm trọng về truy cập, quyền sử dụng hoặc tính đúng có thể cần xử lý ngay bất kể ngân sách còn bao nhiêu.

Với cửa sổ trượt, các quan sát cũ liên tục rời cửa sổ. Ngân sách không “đặt lại” tại một thời điểm đầu tháng như cửa sổ cố định. Hệ thống báo cáo phải phản ánh đúng cách chọn cửa sổ.

## 8. Chuyển SLO thành tiêu chí nghiệm thu có thể kiểm chứng

### 8.1. Mỗi tiêu chí phải có đủ bốn phần

Một tiêu chí tốt nêu **điều kiện thử**, **hành vi mong đợi**, **ngưỡng đạt** và **bằng chứng**.

Ví dụ:

> Với tập nguồn có manifest 10.000 khóa đã chốt, sau khi nạp và công bố, bảng một dòng/đơn phải có đúng tập 10.000 khóa, không trùng và đúng phiên bản theo fixture. Bằng chứng là kết quả so sánh tập khóa, kiểm tra phiên bản và mã lần chạy.

Tiêu chí này cụ thể hơn “dữ liệu phải đầy đủ”. Nó cũng không đòi tầng dữ liệu gốc không có bản sao nếu kiến trúc cho phép lưu bản sao rồi chống trùng ở lớp phục vụ.

### 8.2. Bảng tiêu chí tham khảo

| Nhóm | Kịch bản nghiệm thu | Điều kiện đạt | Bằng chứng cần lưu |
|---|---|---|---|
| Đầy đủ | Nạp phạm vi có tập khóa và phiên bản kỳ vọng | Đích khớp phạm vi đã chốt theo quy tắc | Manifest, kết quả so khóa và phiên bản |
| Tính đúng | Dùng trường hợp biên về tiền, thời gian và trạng thái | Kết quả khớp giá trị kỳ vọng | Fixture và kết quả đối chiếu |
| Chạy lại | Thực thi lại cùng phạm vi | Không tạo thêm hiệu ứng ngoài thiết kế | So sánh đầu ra trước/sau, mã lần chạy |
| Lỗi giữa chừng | Dừng tại điểm sau ghi nhưng trước xác nhận tiến độ | Phục hồi không mất hoặc cộng lặp ngoài chính sách | Log, tiến độ, kiểm tra dữ liệu phục hồi |
| Dữ liệu trễ | Gửi dữ liệu trước và sau ngưỡng đã định nghĩa | Tính hoặc cách ly/điều chỉnh đúng chính sách | Sự kiện thử, trạng thái cửa sổ, kết quả |
| Xóa và cập nhật | Gửi thay đổi nhiều phiên bản và tín hiệu xóa | Đích thể hiện đúng semantics công bố | Thứ tự thay đổi và trạng thái đích |
| Hiệu năng | Chạy bộ tải và cấu hình đại diện | Đạt ngưỡng đo, không tích tụ vượt giới hạn | Metric đầu cuối, tải, cấu hình và phiên bản |
| Schema | Gửi thay đổi tương thích và không tương thích | Chấp nhận hoặc chặn đúng chính sách | Kết quả kiểm tra và cảnh báo |
| Quan sát | Gây lỗi có kiểm soát | Phát hiện, phân loại và chuyển tới chủ sở hữu | Metric, cảnh báo, runbook và thời điểm |
| Truy vết | Chọn một đầu ra cần điều tra | Tìm được nguồn, phạm vi và phiên bản logic liên quan | Lineage, metadata và mã triển khai |
| Quyền truy cập | Kiểm tra vai trò trong phạm vi bàn giao | Chỉ đọc/ghi theo quyền đã thống nhất | Kết quả kiểm tra quyền phù hợp |
| Nạp bù | Tính lại một phạm vi khi luồng thường kỳ đang hoạt động | Kết quả đúng và không xung đột ngoài thiết kế | Kế hoạch, lần chạy và đối soát sau nạp bù |

Không phải pipeline nào cũng cần mọi kịch bản ở cùng độ sâu. Chọn theo cơ chế đang dùng và hậu quả lỗi. Một pipeline không có thao tác xóa vẫn cần nêu rõ nguồn không hỗ trợ xóa hay nhu cầu không bao gồm xóa, thay vì âm thầm bỏ qua đặc tính đó.

### 8.3. Thử tải thành công chưa chứng minh SLO dài hạn

Một bài thử 2 giờ có thể phát hiện nghẽn và chứng minh hệ thống xử lý được một bộ tải cụ thể. Nó không chứng minh tỷ lệ phục vụ trong 30 ngày, nhất là khi chưa bao phủ bảo trì, biến động nguồn hoặc lỗi hiếm.

Nghiệm thu có thể kết hợp kiểm tra chức năng, thử tải, thử phục hồi và kỳ vận hành quan sát. Cần ghi mức bằng chứng đã có và phần tiếp tục đo sau bàn giao. Không báo một mục tiêu dài hạn là “đã chứng minh” từ mẫu ngắn không phù hợp.

## 9. Ví dụ xuyên suốt: bảng đơn hàng cho vận hành

### 9.1. Phạm vi sản phẩm

Bảng `orders_serving` có một dòng cho mỗi đơn. Nó phản ánh trạng thái mới nhất đã được chấp nhận theo tiến độ nguồn. Tầng dữ liệu gốc có thể giữ nhiều sự kiện cho một đơn để truy vết. Khóa và thứ tự phiên bản do nguồn cung cấp; giờ hiển thị dùng `Asia/Ho_Chi_Minh`.

Giả sử nhóm thống nhất ba điều kiện:

- Bảng phục vụ phải đọc được qua giao diện đã chỉ định.
- Tiến độ đã áp dụng không được chậm quá 3 phút so với mốc nguồn mà nhóm có cơ chế xác nhận, kể cả khi không có đơn mới.
- Kiểm tra khóa, phiên bản và đối soát bắt buộc phải đạt cho phạm vi công bố.

Cần có thiết kế thực tế để chứng minh mốc tiến độ. Không thể thay bằng timestamp lớn nhất của một đơn ngẫu nhiên.

### 9.2. Bộ SLI và SLO giả định

| Chỉ số | Định nghĩa | Mục tiêu học tập |
|---|---|---|
| Sẵn sàng sử dụng | Tỷ lệ lần đánh giá mỗi phút đạt đồng thời ba điều kiện trên | Ít nhất 99,9% trong kỳ 30 ngày cố định |
| Độ trễ sự kiện | Phân bố từ xác nhận nguồn đến thay đổi đọc được tại bảng | Theo dõi P95/P99; quy định rõ sự kiện chưa hoàn tất |
| Đối soát phạm vi chốt | So tập khóa và phiên bản theo manifest hoặc cơ chế tham chiếu | Không công bố một phạm vi bị phát hiện không khớp |
| Khôi phục | Thời gian từ sự cố được xác định đến khi dữ liệu phục vụ lại đạt điều kiện | Mục tiêu cụ thể phải được thống nhất và thử theo kịch bản |

Mục tiêu 99,9% ở đây chỉ là dữ kiện minh họa. Không có tỷ lệ mặc định phù hợp mọi pipeline.

### 9.3. Luồng công bố và bằng chứng

Một quy trình có thể gồm:

1. Thu thập thay đổi và ghi thông tin tiến độ.
2. Biến đổi, hợp nhất theo khóa và phiên bản.
3. Chạy kiểm tra bắt buộc trên phạm vi sắp công bố.
4. Công bố một đầu ra nhất quán theo khả năng của nền tảng.
5. Ghi metadata gồm phạm vi nguồn, phiên bản mã, mã lần chạy, kết quả kiểm tra và thời điểm công bố.
6. Đánh giá SLI tại đầu ra người dùng thực sự đọc.

Nếu kiểm tra không đạt và vẫn giữ phiên bản trước, bảng có thể tiếp tục đọc được nhưng sẽ dần vi phạm điều kiện độ mới. Không được đánh dấu sẵn sàng chỉ vì giữ được đầu ra cũ.

Một kiểm tra dbt đạt phản ánh các quy tắc được khai báo và dữ liệu đã kiểm tra. Job Spark hoàn tất phản ánh phần xử lý của nó. Bộ điều phối xanh phản ánh trạng thái tác vụ. SLI đầu cuối phải dùng thêm bằng chứng về đầu ra, phạm vi và tiến độ; không lấy một tín hiệu nội bộ làm đại diện cho tất cả.

## 10. Bài tập: đánh giá SLO và nghiệm thu

### 10.1. Đề bài

Một pipeline batch tạo báo cáo ngày trước trước 08:00 theo `Asia/Ho_Chi_Minh`. Một ngày chỉ đạt khi dữ liệu đủ theo manifest, đạt kiểm tra bắt buộc và được công bố trước 08:00. SLO giả định là ít nhất 99% ngày đạt trong kỳ 30 ngày.

Trong kỳ có:

- 28 ngày đạt đầy đủ trước hạn.
- 1 ngày job hoàn tất lúc 07:45 nhưng phát hiện thiếu dữ liệu; phiên bản đủ và đúng chỉ công bố lúc 08:20.
- 1 ngày lần chạy đầu lỗi; chạy lại và công bố dữ liệu đủ, đúng lúc 07:55.

Một nhóm khác nghiệm thu cùng logic biến đổi trên fixture:

- Nguồn có 10.000 khóa đơn khác nhau đã chốt, có phiên bản kỳ vọng cho từng khóa.
- Gói nạp có thêm 200 bản sao gửi lại, tổng 10.200 dòng.
- Đầu ra một dòng/đơn có 10.000 dòng, nhưng chứa 9.999 khóa khác nhau: một khóa bị lặp và một khóa kỳ vọng bị thiếu.
- Kiểm tra đếm tổng dòng đạt. Chưa có kết quả kiểm tra phiên bản.

Trả lời:

1. Có bao nhiêu ngày đạt SLI phục vụ? SLO có đạt không?
2. Vì sao không dùng số task thành công làm mẫu số trong trường hợp này?
3. Tập nghiệm thu có đạt chỉ vì đủ 10.000 dòng không?
4. Đề xuất tiêu chí và bằng chứng cần bổ sung.

### 10.2. Phần tự đối chiếu

**Câu 1.** Có 29 ngày đạt: 28 ngày đúng ngay từ đầu và ngày chạy lại công bố đúng lúc 07:55. Ngày hoàn tất tác vụ lúc 07:45 nhưng chỉ có dữ liệu đủ, đúng lúc 08:20 không đạt hạn phục vụ.

```text
SLI = 29 / 30 × 100% ≈ 96,67%
```

Không đạt SLO 99%. Với 30 đơn vị đánh giá, ngân sách theo công thức là `30 × 1% = 0,3 ngày`, nên không cho phép trọn một ngày không đạt. Đây là độ phân giải thực tế của mẫu số, không phải lý do để tự loại ngày lỗi.

**Câu 2.** Người dùng cần một báo cáo cho mỗi ngày, không cần một số lượng task thành công. Số lần thử lại là thông tin vận hành. Dùng task làm mẫu số có thể thay đổi tỷ lệ chỉ bằng cách chia pipeline hoặc thêm lần chạy, trong khi mức phục vụ người dùng không thay đổi.

**Câu 3.** Không đạt. Tổng số dòng đúng có thể che thiếu và trùng khóa. Có 200 bản sao ở đầu vào không nhất thiết là lỗi nếu thiết kế cho phép chống trùng, nhưng đầu ra một dòng/đơn không được chứa khóa trùng. Đồng thời chưa có bằng chứng phiên bản là đúng.

**Câu 4.** Cần kiểm tra tính duy nhất, so tập khóa kỳ vọng và thực tế theo cả hai chiều, xác nhận phiên bản, đối soát những giá trị quan trọng và chạy lại để kiểm tra idempotency. Lưu manifest, phiên bản fixture, mã logic, mã lần chạy và kết quả đối chiếu. Nếu kiểm tra không đạt, tiêu chí phải quy định có chặn công bố và phát cảnh báo cho ai.

## 11. Những lỗi định nghĩa thường làm chỉ số sai lệch

- **Chỉ đo các trường hợp đã thành công:** bỏ qua sự kiện chưa tới đích hoặc task không tạo metric.
- **Đổi mẫu số khi có lỗi:** loại nguồn ngừng, ngày cao điểm hay lịch bảo trì sau khi đã thấy kết quả.
- **Dùng tổng dòng thay cho đầy đủ:** không kiểm tra khóa hoặc phiên bản.
- **Nhầm job thành công với sản phẩm sẵn sàng:** bỏ qua thời gian công bố và kiểm tra.
- **Tính trung bình tỷ lệ không có trọng số:** các nhóm có mẫu số khác nhau bị đối xử như nhau.
- **Đặt mục tiêu vượt độ phân giải phép đo:** không nhận ra tác động của một lần không đạt.
- **Không xác định người xử lý:** có dashboard và cảnh báo nhưng không có hành động tiếp theo.
- **Đánh giá SLO bằng một thử tải ngắn:** suy diễn quá phạm vi bằng chứng.

Cách khắc phục là giữ định nghĩa đo minh bạch, phiên bản hóa thay đổi, lưu bằng chứng và xem xét lại cùng người sử dụng. Số đo chỉ hữu ích khi phản ánh được vấn đề có tác động và giúp nhóm quyết định cách cải thiện.

## 12. Câu hỏi tự kiểm tra

- Khi nào một bảng đọc được vẫn không được tính là sẵn sàng sử dụng?
- Vì sao cần giữ riêng số lần đo không xác định?
- Với nguồn ít phát sinh, cách nào giúp phân biệt không có dữ liệu mới với đường thu thập bị dừng?
- Một SLI tổng hợp và các SLI riêng hỗ trợ những quyết định khác nhau như thế nào?
- Những bằng chứng nào phải được lưu để kết quả nghiệm thu có thể kiểm tra lại?
- Khi số liệu sản xuất khác thử nghiệm, nhóm nên đánh giá lại định nghĩa, thiết kế hay cả hai dựa trên điều gì?

SLI, SLO và nghiệm thu tạo một mạch nối từ nhu cầu đến vận hành: xác định điều kiện sử dụng, đo đúng điều kiện đó, chọn mục tiêu có cơ sở và giữ bằng chứng cho từng quyết định. Mức phục vụ trở nên có thể trao đổi và cải thiện khi cả nhóm hiểu rõ đang đo điều gì, trong phạm vi nào và cần làm gì khi không đạt.