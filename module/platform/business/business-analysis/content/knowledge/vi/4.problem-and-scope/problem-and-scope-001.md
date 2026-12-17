# Phân biệt triệu chứng, nguyên nhân gốc và giải pháp được đề xuất sẵn

“Khách hàng được hoàn tiền thừa, hãy thêm một cấp duyệt” nghe như một yêu cầu rõ. Thực ra câu này gộp một nhận định về hiện tượng, một suy đoán về nguyên nhân và một phương án xử lý. Nếu BA tiếp nhận nguyên câu làm yêu cầu, nhóm có thể thay đổi quy trình dù tiền thực tế không hề được hoàn thừa; sai lệch có thể chỉ nằm ở báo cáo.

Trong chương Vấn đề và phạm vi của module BUSINESS_ANALYSIS, bài này hướng dẫn tách ba lớp thông tin trước khi xác định phạm vi giải pháp. Cách làm hỗ trợ khảo sát, mô hình hóa quy trình, đặc tả quy tắc, đối soát SQL và thiết kế tiêu chí nghiệm thu đúng vấn đề.

Sau bài học, bạn có thể:

- Phân biệt triệu chứng, cơ chế gây ra hiện tượng, nguyên nhân gốc và đề xuất giải pháp.
- Viết giả thuyết có cách kiểm chứng thay vì dùng suy đoán như kết luận.
- Sử dụng 5 Whys và sơ đồ nguyên nhân để tổ chức khảo sát, đồng thời nhận ra giới hạn của chúng.
- Phát biểu vấn đề có bằng chứng và chọn việc phân tích tiếp theo phù hợp.

## 1. Tách bốn loại phát biểu

| Loại phát biểu | Ý nghĩa | Ví dụ |
|---|---|---|
| Triệu chứng hoặc hiện tượng | Dấu hiệu quan sát được cho thấy có thể có vấn đề | Báo cáo ghi tổng tiền hoàn là 700.000 đồng |
| Giả thuyết nguyên nhân | Cách giải thích có thể đúng nhưng còn cần kiểm tra | Báo cáo có thể cộng cả bản ghi yêu cầu gửi lại |
| Nguyên nhân đã được chứng minh trong phạm vi | Điều kiện hoặc cơ chế có bằng chứng tạo ra hiện tượng | Công thức báo cáo cộng tiền của ba lần nhận yêu cầu, trong đó một lần gửi lại bị tính thêm |
| Giải pháp được đề xuất | Cách can thiệp được nêu ra để thay đổi kết quả | Thêm cấp duyệt, đổi công thức hoặc bổ sung đối soát |

**Nguyên nhân gốc** là nguyên nhân nền tảng có ý nghĩa đối với phạm vi vấn đề, mà việc xử lý có thể ngăn hoặc giảm khả năng tái diễn. Từ “gốc” không có nghĩa luôn tồn tại một nguyên nhân duy nhất, nằm sâu nhất trong mọi hệ thống hoặc có thể xác định chỉ sau một cuộc họp.

Một sự cố có thể cần nhiều điều kiện cùng xuất hiện: yêu cầu được gửi lại, báo cáo đếm sai đơn vị và không có kiểm tra đối chiếu. Phải chứng minh vai trò của từng điều kiện thay vì gom thành một nhãn chung như “lỗi con người”.

### Một phát biểu có thể chứa nhiều lớp

“Vì nhân viên thiếu cẩn thận nên khách được hoàn thừa, cần thêm duyệt” có ít nhất ba điểm cần làm rõ:

- Có bằng chứng giao dịch cho thấy tiền thực sự được hoàn thừa không?
- Hành động nào đã xảy ra và cơ chế nào tạo sai lệch; có phải do “thiếu cẩn thận” không?
- Một cấp duyệt mới có tác động vào cơ chế đó hay chỉ tăng một bước?

BA cần phân tách để kiểm tra, không phủ nhận người phản ánh. Phản ánh thường là tín hiệu hữu ích; mức chắc chắn của mỗi phần phải được đánh giá riêng.

## 2. Mô tả hiện tượng trước khi giải thích

### 2.1. Làm rõ điều quan sát được

Một mô tả hiện tượng cần có:

- Đối tượng hoặc nhóm bị ảnh hưởng.
- Thời điểm, phạm vi và nguồn quan sát.
- Kết quả thực tế khác kết quả mong muốn ở điểm nào.
- Mức độ hoặc số lượng, nếu có dữ liệu đáng tin.
- Điều chưa biết và bằng chứng còn thiếu.

Ví dụ, “báo cáo của đơn O900 hiển thị 700.000 đồng tiền đã hoàn, còn sổ giao dịch xác nhận 500.000 đồng” rõ hơn “hệ thống hoàn tiền sai”. Phát biểu thứ hai chưa phân biệt lỗi hiển thị, lỗi tổng hợp, lỗi trạng thái và lỗi chuyển tiền.

### 2.2. Phân biệt quan sát với diễn giải

| Quan sát có thể kiểm tra | Diễn giải chưa đủ cơ sở |
|---|---|
| Nhật ký có ba lần nhận yêu cầu | Đã chuyển tiền ba lần |
| Cùng mã yêu cầu xuất hiện hai lần | Người dùng đã tạo hai ý định hoàn tiền độc lập |
| Số báo cáo khác tổng giao dịch thành công | Đối tác thanh toán xử lý sai |
| Một trường hợp có sai lệch | Mọi giao dịch trong tháng đều bị sai |

Định danh và ý nghĩa bản ghi là nền tảng. Một dòng nhật ký, một yêu cầu nghiệp vụ và một giao dịch tài chính có thể là ba đơn vị khác nhau.

### 2.3. Xác định kết quả mong muốn từ nguồn nào

Không tự chọn một con số “có vẻ đúng”. Kết quả mong muốn cần dựa trên quy tắc, nguồn dữ liệu và phạm vi đã xác nhận. Khi báo cáo tên là “tiền đã hoàn”, phải biết trạng thái nào chứng minh tiền đã hoàn và nguồn nào là căn cứ.

Nếu chỉ có nhật ký gửi yêu cầu, chưa thể suy ra toàn bộ giao dịch thành công. BA có thể ghi nhận khả năng đếm trùng nhưng vẫn cần bằng chứng kết quả tài chính.

## 3. Xây giả thuyết nguyên nhân có thể kiểm chứng

Một giả thuyết tốt nêu được:

> **Điều kiện hoặc cơ chế** có thể tạo ra **hiện tượng**, và nếu giả thuyết đúng thì có thể quan sát **bằng chứng dự đoán**.

Ví dụ:

> Báo cáo cộng tiền theo từng dòng nhận yêu cầu. Nếu đúng, yêu cầu gửi lại với cùng mã vẫn làm tổng báo cáo tăng, dù không có giao dịch hoàn thành công mới.

Có thể dùng bảng giả thuyết:

| Giả thuyết | Bằng chứng cần tìm | Điều gì có thể bác bỏ? |
|---|---|---|
| H1: Đã tạo thêm giao dịch hoàn | Mã giao dịch, số tiền, trạng thái và kết quả đối soát | Sổ đầy đủ chỉ xác nhận hai giao dịch đúng và không có khoản khác |
| H2: Báo cáo cộng bản ghi gửi lại | Nguồn báo cáo, công thức, đơn vị dòng, mã yêu cầu | Báo cáo chỉ tổng hợp giao dịch duy nhất đã thành công và vẫn có sai lệch |
| H3: Dữ liệu chưa đồng bộ | Thời điểm chốt, cập nhật trạng thái và dữ liệu đến muộn | Hai nguồn cùng phạm vi, cùng thời điểm và đã được đối soát đầy đủ |
| H4: Có điều chỉnh khác chưa được đưa vào phân tích | Hồ sơ điều chỉnh và phạm vi giao dịch | Dữ kiện hoặc đối soát xác nhận không có điều chỉnh khác |

Không cần kiểm tra mọi khả năng có thể tưởng tượng. Ưu tiên giả thuyết có khả năng giải thích hiện tượng, tác động lớn đến quyết định và có bằng chứng tiếp cận được.

### Phân biệt tương quan và cơ chế

Nếu mọi báo cáo sai đều có bản ghi gửi lại, đó là dấu hiệu hỗ trợ khảo sát. Chưa đủ để nói bản tin gửi lại tự tạo lỗi: hệ thống có thể nhận diện đúng nhưng một phép nối hoặc phép tổng hợp ở bước sau làm nhân số dòng.

Cần lần theo thông tin từ sự kiện đến kết quả, xác định nơi đơn vị bị thay đổi hoặc điều kiện bị bỏ qua. Khi thử lại với dữ liệu kiểm soát, kiểm tra kết quả có thay đổi theo cơ chế giả định không.

## 4. Dùng 5 Whys để đi sâu, không dùng số lần hỏi làm bằng chứng

5 Whys là cách liên tục hỏi vì sao để tìm các điều kiện đứng sau một hiện tượng. Không nhất thiết phải hỏi đúng năm lần; có thể có nhiều nhánh.

Một chuỗi khảo sát minh họa:

1. **Vì sao báo cáo ghi 700.000 đồng?** Vì công thức cộng ba dòng trong nhật ký nhận yêu cầu.
2. **Vì sao có ba dòng?** Vì có hai yêu cầu, trong đó yêu cầu thứ hai được gửi lại.
3. **Vì sao gửi lại làm tổng tiền “đã hoàn” tăng?** Vì công thức đang xem mỗi lần nhận là một khoản hoàn, không dựa trên giao dịch thành công.
4. **Vì sao công thức dùng đơn vị đó?** Cần kiểm tra định nghĩa chỉ số, yêu cầu ban đầu và cách rà soát.
5. **Vì sao lỗi chưa được phát hiện sớm?** Cần kiểm tra dữ liệu nghiệm thu và cơ chế đối soát, chưa thể kết luận chỉ từ phép tính mẫu.

Ba câu đầu có thể được chứng minh bằng dữ liệu và công thức được cung cấp. Hai câu sau là hướng khảo sát. Không tự điền “do chưa đào tạo” hoặc “do thiếu trách nhiệm” nếu không có bằng chứng.

### Giới hạn cần kiểm soát

- Một chuỗi thẳng có thể che nhiều nguyên nhân cùng tham gia.
- Người tham gia có thể chọn câu trả lời thuận với giải pháp đã thích.
- Hỏi sâu không làm câu trả lời tự đáng tin hơn.
- Dừng ở tên một cá nhân không chỉ ra cơ chế khiến lỗi có thể tái diễn.
- Tiếp tục hỏi vô hạn có thể đi ra ngoài phạm vi quyết định cần giải quyết.

Dừng khi đã có nguyên nhân có ý nghĩa, bằng chứng đủ cho hành động trong phạm vi và phần chưa biết được nêu rõ. Nếu chưa đủ, ghi nhận cần điều tra tiếp thay vì gắn nhãn “nguyên nhân gốc” cho câu trả lời cuối cùng.

## 5. Dùng sơ đồ nguyên nhân để mở rộng giả thuyết

Có thể nhóm các yếu tố theo quy trình, quy tắc, dữ liệu, công nghệ, trách nhiệm và môi trường bên ngoài. Đây là cách tổ chức câu hỏi, không phải khẳng định nhóm nào cũng có lỗi.

```text
                      Sai lệch số tiền trên báo cáo
                                 ↑
       ┌─────────────┬────────────┼────────────┬─────────────┐
     Dữ liệu      Quy tắc      Quy trình   Công nghệ   Trách nhiệm
  Đơn vị dòng?  “Đã hoàn” là  Đối soát ở  Phép nối?  Ai xác nhận
  Khóa trùng?   trạng thái    bước nào?   Tổng hợp?  định nghĩa?
                nào?
```

Sau khi liệt kê, chọn giả thuyết để kiểm tra và cập nhật trạng thái: được hỗ trợ, bị bác bỏ trong phạm vi hoặc chưa đủ dữ liệu. Một sơ đồ nhiều nhánh nhưng không có kiểm chứng chỉ là danh sách khả năng.

Khi hai nhóm đưa ra nguyên nhân khác nhau, có thể cả hai đang nói về hai hiện tượng khác nhau. Hãy quay về phạm vi: tiền chuyển thực tế, số hiển thị, thời gian xử lý hay phản hồi khách hàng. Làm rõ đối tượng trước khi tranh luận nguyên nhân.

## 6. Tình huống giả lập: đơn hàng và yêu cầu hoàn gửi trùng

### 6.1. Dữ kiện nghiệp vụ

- Đơn hàng `O900` trị giá **900.000 đồng**.
- Có hai lần hoàn: yêu cầu `R01` với **300.000 đồng** và yêu cầu `R02` với **200.000 đồng**.
- **Yêu cầu thứ hai R02 được gửi trùng** một lần với cùng nội dung.
- Trong bài tập, cặp `(mã đơn hàng, mã yêu cầu)` nhận diện một yêu cầu nghiệp vụ.

Hai yêu cầu là hai ý định hoàn khác nhau; lần gửi lại R02 không tạo một ý định hoàn thứ ba. Bản ghi nhận yêu cầu chưa tự chứng minh chuyển tiền thành công.

**Nhật ký nhận:** mỗi dòng là một lần nhận yêu cầu.

| log_id | order_id | request_id | amount_vnd |
|---|---|---|---:|
| L01 | O900 | R01 | 300.000 |
| L02 | O900 | R02 | 200.000 |
| L03 | O900 | R02 | 200.000 |

**Sổ giao dịch đã đối soát tại cùng thời điểm quan sát:** mỗi mã giao dịch có đúng một dòng; SUCCEEDED nghĩa là thành công.

| refund_id | order_id | request_id | amount_vnd | status |
|---|---|---|---:|---|
| F01 | O900 | R01 | 300.000 | SUCCEEDED |
| F02 | O900 | R02 | 200.000 | SUCCEEDED |

Tại thời điểm đó, dữ kiện bài tập xác nhận không có giao dịch hoàn, khoản đang chờ hoặc điều chỉnh nào khác. Phần giá trị đơn chưa hoàn được tính bằng giá trị đơn trừ tổng tiền hoàn thành công; phép tính không tự xác định quyền được hoàn thêm theo chính sách thực tế.

### 6.2. Yêu cầu tiếp nhận ban đầu

Người phản ánh nói:

> “Báo cáo hoàn tiền ghi 700.000 đồng. Chắc hệ thống đã hoàn thừa vì yêu cầu gửi hai lần. Hãy thêm một cấp duyệt trước mọi khoản hoàn.”

BA cần tách:

| Nội dung | Trạng thái ban đầu |
|---|---|
| Báo cáo ghi 700.000 đồng | Hiện tượng cần đối chiếu với báo cáo và nguồn |
| Hệ thống đã hoàn thừa | Giả thuyết về kết quả tài chính |
| Do gửi lại nên hoàn thêm | Giả thuyết cơ chế |
| Thêm một cấp duyệt | Đề xuất giải pháp |

Sổ giao dịch mẫu cho thấy tổng hoàn thành công là **500.000 đồng** và phần chưa hoàn là **400.000 đồng**. Trong phạm vi dữ kiện mẫu đầy đủ, nhận định đã chuyển thừa 200.000 đồng không được hỗ trợ.

### 6.3. Kiểm tra cơ chế của báo cáo

Giả sử nguồn báo cáo được cung cấp đúng là truy vấn sau trên nhật ký:

```sql
SELECT
    order_id,
    SUM(amount_vnd) AS refunded_amount_vnd
FROM refund_request_logs
WHERE order_id = 'O900'
GROUP BY order_id;
```

Truy vấn cộng 300.000 + 200.000 + 200.000, nên cho 700.000 đồng. Nó tính tổng số tiền ghi trên các lần nhận, nhưng đặt tên kết quả như tiền đã hoàn. Đây là cơ chế trực tiếp gây sai số trong báo cáo mẫu.

Một truy vấn đối chiếu trên sổ giao dịch mẫu là:

```sql
SELECT
    order_id,
    SUM(amount_vnd) AS succeeded_refund_amount_vnd
FROM refund_transactions
WHERE order_id = 'O900'
  AND status = 'SUCCEEDED'
GROUP BY order_id;
```

Kết quả là 500.000 đồng. Truy vấn này phù hợp với giả định đã cho: mỗi mã giao dịch có một dòng và sổ đã đối soát đầy đủ tại thời điểm quan sát. Nếu nguồn thực tế lưu nhiều phiên bản trạng thái, phải xác định đơn vị và bản ghi phù hợp trước khi cộng.

Đã có bằng chứng cho lỗi chọn nguồn hoặc đơn vị tổng hợp của báo cáo mẫu. Chưa có bằng chứng giải thích vì sao đặc tả, phát triển hoặc rà soát đã chọn cách tính đó. Phần nguyên nhân nền tảng cần được khảo sát tiếp nếu mục tiêu là ngăn tái diễn ở nhiều báo cáo.

### 6.4. Vì sao thêm duyệt chưa phải lựa chọn có căn cứ?

Một cấp duyệt mới tác động vào việc cho phép thực hiện khoản hoàn. Lỗi đã chứng minh trong mẫu lại nằm ở việc lấy các lần nhận yêu cầu để báo cáo tiền đã hoàn. Thêm duyệt có thể không sửa công thức báo cáo và có thể tạo thêm công việc hoặc chờ.

Điều đó chưa chứng minh mọi cơ chế duyệt đều không cần. Nếu một nhu cầu kiểm soát khác tồn tại, cần phân tích riêng. Trong vấn đề hiện tại, trước hết phải sửa cách hiểu đơn vị và kiểm chứng phạm vi sai lệch, rồi đánh giá phương án đáp ứng nhu cầu đó.

Cũng không nên khẳng định cơ chế nhận diện gửi lại đã hoàn hảo chỉ vì mẫu có đúng hai giao dịch. Mẫu này xác nhận kết quả tại thời điểm quan sát; kiểm tra độ bền của giải pháp cần thêm kịch bản như gửi lại khi giao dịch đang chờ hoặc khi phản hồi đến muộn.

## 7. Từ nguyên nhân đến phạm vi thay đổi

Sau khi có bằng chứng, cần xác định lớp thay đổi phù hợp:

| Phát hiện | Phạm vi có thể cần phân tích | Bằng chứng cần trước khi quyết định |
|---|---|---|
| Một báo cáo dùng sai đơn vị dòng | Định nghĩa chỉ số, nguồn và công thức của báo cáo | Công thức hiện tại, dữ liệu mẫu, yêu cầu sử dụng |
| Nhiều báo cáo cùng hiểu sai khái niệm | Thuật ngữ, quản lý định nghĩa, rà soát và kiểm thử | Các báo cáo liên quan và cơ chế dùng chung |
| Có giao dịch thực sự phát sinh lặp | Quy trình, nhận diện yêu cầu, thực thi và đối soát | Giao dịch xác nhận, chuỗi sự kiện và dữ liệu liên quan |
| Chỉ có phản hồi chưa rõ trạng thái | Theo dõi, đối soát, thông tin vận hành và khách hàng | Dấu thời gian, trạng thái nguồn và kết quả xác nhận |

Không mở rộng từ một lỗi mẫu thành chương trình thay toàn bộ hệ thống nếu chưa có bằng chứng. Cũng không thu hẹp đến sửa một con số tĩnh nếu cơ chế tính vẫn tạo lỗi với yêu cầu gửi lại tiếp theo.

### Biện pháp tạm thời và xử lý nguyên nhân

Một biện pháp tạm có thể giúp người sử dụng tránh quyết định sai trong khi phân tích tiếp, chẳng hạn đánh dấu báo cáo đang đối soát hoặc cung cấp số đã xác minh trong phạm vi được chấp thuận. Biện pháp đó phải có giới hạn và người chịu trách nhiệm.

Xử lý cơ chế tính sai cần kiểm tra định nghĩa, nguồn và dữ liệu kiểm chứng. Xử lý nguyên nhân nền tảng có thể cần cải thiện cách xác nhận thuật ngữ hoặc bộ dữ liệu nghiệm thu nếu điều tra chứng minh đó là khoảng thiếu. Không gọi một biện pháp là “xử lý tận gốc” chỉ vì nó có phạm vi lớn.

## 8. Thực hành: viết lại phát biểu vấn đề

### Đề bài

Dùng đúng dữ kiện, hai bảng và truy vấn báo cáo ở phần 6. Nhóm có các nhận định:

| Mã | Nhận định |
|---|---|
| A01 | Báo cáo ghi 700.000 đồng tiền đã hoàn cho O900 |
| A02 | Khách chắc chắn đã nhận 700.000 đồng |
| A03 | R02 xuất hiện hai lần trong nhật ký nhận |
| A04 | Cần cấm mọi lần gửi lại để không hoàn trùng |
| A05 | Công thức đang cộng tiền của mỗi lần nhận yêu cầu |
| A06 | Không có ca dữ liệu gửi lại trong nghiệm thu, nên lỗi mới lọt qua |
| A07 | Chỉ cần dùng SUM(DISTINCT amount_vnd) là giải quyết được |
| A08 | Nguyên nhân gốc là người dùng bấm nhiều lần |

Bài chưa cung cấp hồ sơ nghiệm thu, bằng chứng người dùng bấm lại hay cơ chế thử lại của hệ thống. Các nhận định về những phần đó phải được xem xét theo đúng mức bằng chứng.

Hãy thực hiện:

1. Phân loại A01–A08 thành hiện tượng, dữ kiện, giả thuyết nguyên nhân hoặc đề xuất.
2. Chỉ ra nội dung được hỗ trợ, bị bác bỏ trong phạm vi hoặc còn chưa rõ.
3. Viết một phát biểu vấn đề gồm phạm vi, chênh lệch, bằng chứng và giới hạn.
4. Nêu cơ chế trực tiếp đã xác định; viết ba câu hỏi để khảo sát nguyên nhân nền tảng.
5. Giải thích điểm yếu của A04 và A07.
6. Đề xuất hai nhóm tiêu chí nghiệm thu phù hợp với vấn đề, tách kiểm tra báo cáo khỏi kiểm tra giao dịch.

### Tự đối chiếu: phân loại và mức bằng chứng

| Nhận định | Đánh giá |
|---|---|
| A01 | Hiện tượng được dữ kiện báo cáo xác nhận |
| A02 | Kết luận về giao dịch bị bác bỏ trong phạm vi sổ đầy đủ của bài: tổng thành công là 500.000 đồng |
| A03 | Dữ kiện nhật ký được xác nhận; không tự chứng minh hai giao dịch |
| A04 | Đề xuất giải pháp chưa phân tích tác động; gửi lại có thể cần thiết khi chưa nhận phản hồi |
| A05 | Cơ chế trực tiếp được truy vấn báo cáo xác nhận |
| A06 | Giả thuyết về khoảng thiếu nghiệm thu; chưa có hồ sơ để kiểm chứng |
| A07 | Đề xuất kỹ thuật có nguy cơ sai; loại theo số tiền không phải nhận diện theo yêu cầu hoặc giao dịch |
| A08 | Kết luận nguyên nhân chưa có bằng chứng; chưa biết ai hoặc thành phần nào gửi lại |

Một yêu cầu gửi lại có thể do cơ chế truyền hoặc thử lại, không nhất thiết do người dùng bấm. Dù biết tác nhân gửi, vẫn phải kiểm tra vì sao sự kiện đó làm số “tiền đã hoàn” tăng.

### Tự đối chiếu: phát biểu vấn đề

Một cách viết phù hợp:

> Tại thời điểm đối soát của mẫu O900, báo cáo tiền đã hoàn hiển thị 700.000 đồng, cao hơn 200.000 đồng so với hai giao dịch thành công có tổng 500.000 đồng. Truy vấn báo cáo cộng ba dòng nhận yêu cầu, gồm một lần gửi lại R02. Chưa có bằng chứng lỗi này xuất hiện ở các đơn khác hoặc đã gây chuyển tiền thừa; nguyên nhân của việc chọn sai đơn vị báo cáo cần khảo sát thêm.

Ba câu hỏi tiếp theo có thể là:

- “Tiền đã hoàn” được định nghĩa và xác nhận ở yêu cầu ban đầu ra sao, ai sở hữu định nghĩa?
- Người thực hiện đã hiểu một dòng nguồn là lần nhận hay giao dịch, và nguồn nào được chọn dựa trên căn cứ nào?
- Bộ dữ liệu nghiệm thu và cơ chế đối soát có trường hợp gửi lại, cùng số tiền ở các yêu cầu độc lập, trạng thái chờ và dữ liệu đến muộn không?

Câu trả lời cần dựa vào nguồn và người liên quan. Không điền sẵn giả thuyết “thiếu đào tạo” hoặc “thiếu quy trình” chỉ vì chúng thường xuất hiện trong sơ đồ nguyên nhân.

### Tự đối chiếu: đánh giá giải pháp được đề xuất

Cấm gửi lại có thể khiến một yêu cầu không rõ kết quả bị bỏ dở khi phản hồi thất lạc; đề xuất này còn chưa sửa cách báo cáo đếm đơn vị. Cần làm rõ cơ chế nhận diện cùng một yêu cầu và cách truy vấn kết quả, thay vì coi gửi lại luôn là hành vi sai.

`SUM(DISTINCT amount_vnd)` loại các giá trị số tiền bằng nhau, không loại cùng một yêu cầu. Trong một trường hợp độc lập khác, hai yêu cầu hợp lệ cùng 200.000 đồng phải được tính cả hai nếu đã thành công. Vì vậy một truy vấn tình cờ cho 500.000 đồng ở mẫu hiện tại chưa chứng minh cách sửa là đúng tổng quát.

Cần tổng hợp theo đúng nguồn giao dịch, trạng thái và định danh đã xác nhận; cách xử lý dữ liệu cụ thể phụ thuộc cấu trúc nguồn thực tế.

### Tự đối chiếu: tiêu chí nghiệm thu và giới hạn

Nhóm tiêu chí **báo cáo** cần chứng minh số liệu khớp tổng giao dịch thành công tại cùng thời điểm chốt, không tăng chỉ vì thêm bản ghi nhận lại cùng yêu cầu, và vẫn tính đủ các giao dịch độc lập có cùng số tiền. Cần xử lý rõ nguồn có nhiều phiên bản hoặc trạng thái chưa hoàn tất nếu thuộc phạm vi.

Nhóm tiêu chí **thực hiện giao dịch** cần chứng minh yêu cầu gửi lại với cùng định danh và nội dung không tự tạo thêm khoản hoàn; phản hồi tham chiếu kết quả hoặc trạng thái phù hợp của yêu cầu đã có. Cần thêm kịch bản trạng thái chờ, phản hồi chậm hoặc xử lý gần đồng thời nếu kiểm chứng giải pháp thực tế.

Nhóm thứ nhất sửa và kiểm tra vấn đề báo cáo đã được chứng minh. Nhóm thứ hai kiểm tra một khả năng liên quan mà mẫu đơn lẻ chưa đủ để khẳng định mọi trường hợp đều đúng. Phạm vi thực hiện từng nhóm phải được xác nhận dựa trên nhu cầu và bằng chứng.

## 9. Tự kiểm tra trước khi nhận một giải pháp làm yêu cầu

- Hiện tượng đã được mô tả bằng nguồn và phạm vi cụ thể chưa?
- Đã phân biệt tiền chuyển thực tế, trạng thái và thông tin trên báo cáo chưa?
- Giả thuyết nguyên nhân có bằng chứng dự đoán và cách bác bỏ không?
- Nguyên nhân trực tiếp và nguyên nhân nền tảng đã được tách rõ chưa?
- Có khả năng nhiều yếu tố cùng tạo ra hiện tượng không?
- Giải pháp đề xuất tác động vào cơ chế nào, với điều kiện và đánh đổi gì?
- Phần chưa biết đã có câu hỏi, nguồn kiểm tra và người cần tham gia chưa?

Khi các lớp này rõ, BA có thể trao đổi lại đề nghị ban đầu bằng một vấn đề có căn cứ, thay vì mặc định giải pháp được nhắc tới đầu tiên là phạm vi phải xây. Việc phân tích khi đó hướng vào kết quả cần sửa và bằng chứng cho thấy cách sửa đã có tác dụng.