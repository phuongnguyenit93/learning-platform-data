# Xác định chủ sở hữu, nguồn chuẩn và trách nhiệm quản trị dữ liệu

Hai báo cáo có thể cùng ghi số tiền, cấp duyệt hoặc trạng thái giao hàng nhưng cho kết quả khác nhau. Một nguồn chứa giá trị hiện tại, nguồn khác giữ lịch sử; một trường được cập nhật khi mở danh sách nhưng lại mang nhãn “bắt đầu xem xét”. Nếu chỉ chọn hệ thống quen dùng hoặc bản mới nhất, BA có thể đối chiếu sai dù dữ liệu được chuyển đầy đủ.

Quản trị dữ liệu cần làm rõ ai có trách nhiệm về ý nghĩa và chất lượng, nguồn nào được dùng cho khẳng định cụ thể, ai được tạo/sửa/xem và cách giải quyết sai lệch. “Nguồn chuẩn” phải gắn với đối tượng, thuộc tính, thời điểm cùng mục đích, không phải nhãn cho phép một hệ thống luôn thắng mọi nguồn khác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trách nhiệm nghiệp vụ, điều phối chất lượng, quản lý kỹ thuật và sử dụng dữ liệu.
- Xác định nguồn có thẩm quyền cho từng nội dung, phạm vi cùng thời điểm.
- Lập bảng quản trị dữ liệu có người phụ trách, quyền, chất lượng, dòng chuyển và cơ chế xử lý sai lệch.
- Phân biệt dữ liệu nguồn, bản sao, dữ liệu dẫn xuất và bản chụp hiện tại với lịch sử.
- Dùng tình huống cụ thể để kiểm tra việc chọn nguồn không làm mất lỗi, gộp nhầm hoặc tạo kết luận vượt bằng chứng.

## 1. Chủ sở hữu dữ liệu là trách nhiệm, không chỉ là nơi lưu

Tên vai trò khác nhau giữa các tổ chức. Trong bài, dùng các mô tả trách nhiệm sau để phân tích; không tự gán quyền theo chức danh.

| Trách nhiệm | Câu hỏi chính | Đóng góp điển hình |
|---|---|---|
| Chủ sở hữu nghiệp vụ của miền dữ liệu | Ai chịu trách nhiệm quyết định ý nghĩa, mục đích sử dụng và các quy tắc trong phạm vi được giao? | Xác nhận định nghĩa, mức chất lượng cần có, quyền nghiệp vụ và ưu tiên xử lý sai lệch. |
| Người điều phối/quản trị chất lượng dữ liệu | Ai duy trì định nghĩa, theo dõi vấn đề và phối hợp các bên? | Giữ từ điển, theo dõi chất lượng, phân loại sai lệch, điều phối sửa theo đúng quyền. |
| Đơn vị quản lý kỹ thuật | Ai vận hành nơi lưu, giao tiếp, quyền công cụ và cơ chế kỹ thuật? | Thực hiện lưu/truyền, kiểm soát truy cập theo quyết định, sao lưu và xử lý kỹ thuật trong phân công. |
| Người tạo/cập nhật dữ liệu | Ai ghi nhận hoạt động và căn cứ nào cho giá trị? | Tạo phiếu, xác nhận chứng từ, phát sự kiện, ghi hành động. |
| Người sử dụng dữ liệu | Ai đọc, tính toán, báo cáo hoặc ra quyết định từ nguồn? | Dùng đúng định nghĩa/phạm vi, công bố giới hạn, báo sai lệch. |

Một người có thể giữ nhiều trách nhiệm, nhưng cần chỉ rõ phần nào. Nhóm kỹ thuật giữ cơ sở dữ liệu không mặc nhiên có quyền đổi chính sách tiền. Người sở hữu nghiệp vụ không nhất thiết trực tiếp cấp tài khoản hoặc sửa từng dòng. Người dùng dữ liệu không được tự điều chỉnh nguồn để báo cáo đẹp hơn.

### Không dùng chữ “sở hữu” theo nghĩa được làm mọi việc

Quyền cần gắn hành động, đối tượng, phạm vi và điều kiện. Chủ sở hữu có thể xác nhận ý nghĩa và cách sử dụng trong phạm vi, nhưng vẫn phải tuân theo cơ chế về thông tin, bảo mật và trách nhiệm khác áp dụng. Nếu vượt quyền, phải có người hoặc cơ chế quyết định phù hợp.

Cũng không có nghĩa người sở hữu dữ liệu được tự cấp quyền chấp thuận giao dịch nghiệp vụ. Quyền quản trị nguồn nhật ký, quyền thay chính sách và quyền duyệt một phiếu là các quyền khác nhau.

## 2. Nguồn chuẩn trả lời một câu hỏi cụ thể

Trong bài, nguồn chuẩn là nguồn được xác nhận để làm căn cứ cho một nội dung dữ liệu trong phạm vi và mục đích đã nêu. Có thể gọi là nguồn có thẩm quyền hoặc system of record tùy tổ chức, nhưng cần thống nhất ý nghĩa.

| Câu hỏi | Nguồn có thể cần | Vì sao không chọn chung một nguồn? |
|---|---|---|
| Số tiền phiếu lúc phân lần đầu là bao nhiêu? | Bản chụp/phiên bản hoặc dấu vết đầu vào tại thời điểm phân. | Màn hình hiện tại có thể đã sửa tiền. |
| Cấp được phân lần đầu là ai? | Lịch sử phân công đã được xác nhận ý nghĩa. | Cấp hiện tại có thể đã được chuyển về đúng. |
| Phiếu hiện có đủ chứng từ không? | Nguồn chứng từ hiện hành trong phạm vi. | Không tự chứng minh đã đủ ở lần phân đầu. |
| Người duyệt bắt đầu xem xét lúc nào? | Sự kiện phản ánh việc thực sự bắt đầu theo định nghĩa. | Mở danh sách hoặc có quyết định là mốc khác. |
| Sự kiện giao hàng nào đã xảy ra? | Nguồn sự kiện được đối tác/nghiệp vụ xác nhận cùng phạm vi. | Kênh thông báo có thể thiếu hoặc nhận khác thứ tự. |
| Tổng tiền đã hoàn thành công? | Nguồn giao dịch tiền thành công độc lập, liên kết yêu cầu. | Bảng thông điệp có thể có bản gửi lại. |

Một hệ thống có thể là nguồn cho một trường nhưng chỉ là bản sao cho trường khác. Một bản sao đúng và kịp thời có thể phục vụ hiển thị; khi cần đối soát lịch sử hoặc giải quyết mâu thuẫn, phải biết nó được tạo từ đâu và có giới hạn gì.

### Tách nguồn của giá trị với người quyết định nghĩa

Nguồn kỹ thuật phát trường `started_at` không tự quyết định rằng đây là “bắt đầu xem xét” nghiệp vụ. Chủ thể có hiểu biết và quyền liên quan phải xác nhận ý nghĩa; nhóm hệ thống làm rõ lúc ghi và cơ chế. Cần cả hai để sử dụng đúng phép đo.

Tương tự, một trạng thái bên ngoài có thể cần ánh xạ sang khái niệm nội bộ. Không tự đổi ý nghĩa chỉ vì tên gần giống hoặc giá trị đến sau.

## 3. Lập danh mục nguồn và trách nhiệm ở mức cần thiết

Một bảng quản trị có thể gồm:

```text
Miền/đối tượng và thuộc tính/nhóm dữ liệu:
Định nghĩa, đơn vị, phạm vi và thời điểm:
Chủ sở hữu nghiệp vụ, phạm vi quyền cùng nguồn xác nhận:
Người điều phối chất lượng, đơn vị kỹ thuật và người cập nhật:
Nguồn chuẩn, bản sao, dữ liệu dẫn xuất và dòng chuyển:
Quyền tạo/sửa/xem/xuất, điều kiện và người quyết định:
Quy tắc chất lượng, cách kiểm tra và kỳ theo dõi:
Phiên bản/hiệu lực, lịch sử cần giữ, xử lý dữ liệu cũ:
Sai lệch, người nhận, mức ưu tiên và cách giải quyết:
Căn cứ lưu giữ/chia sẻ và câu hỏi mở:
```

Không cần mỗi trường đều có một người riêng hoặc mỗi cột là một danh sách tên dài. Có thể dùng vai trò cùng miền dữ liệu, liên kết tới phân công. Điều quan trọng là người đọc biết ai chịu trách nhiệm và câu hỏi nào cần ai xác nhận.

Một trường chưa có chủ sở hữu hoặc nguồn chưa được chấp thuận là khoảng trống quản trị. Ghi nội dung, tác động và người cần quyết định, không điền tên BA chỉ vì BA đang lập bảng.

### Quyền sửa khác quyền đề nghị sửa

Người dùng có thể báo một số tiền sai. Người điều phối chất lượng xác minh và đưa tới nguồn có trách nhiệm. Người được phép sửa thực hiện theo quy trình, giữ căn cứ cùng lịch sử cần thiết. Không cho mọi báo cáo tự sửa một bản sao để “khớp”, vì các bản sẽ không còn cùng nguồn.

Sửa đúng dữ liệu cũng không đồng nghĩa xóa mọi dấu vết cũ. Với thông tin giao dịch, quyền hoặc quyết định, cần biết điều gì đã xảy ra cùng cách điều chỉnh hợp lệ. Không tự đặt quy tắc hồi tố khi chưa có căn cứ.

## 4. Biết dữ liệu đã đi qua những bước nào

Dòng dữ liệu, thường gọi là lineage, giúp lần từ kết quả về nguồn cùng các biến đổi có ý nghĩa.

```mermaid
flowchart LR
    A[Sự kiện hoặc đầu vào có nguồn] --> B[Tiếp nhận và kiểm tra]
    B --> C[Chuẩn hóa, ánh xạ theo quy tắc]
    C --> D[Nguồn đã được quản lý]
    D --> E[Tổng hợp hoặc bản sao phục vụ]
    E --> F[Báo cáo và quyết định]
```

Cần biết ở mỗi bước:

- Mã nào liên kết cùng đối tượng, yêu cầu hoặc sự kiện?
- Giá trị nào được đổi, đổi theo phiên bản quy tắc nào?
- Dữ liệu thiếu, trùng hoặc xung đột được xử lý ra sao?
- Thời điểm xảy ra, nhận, cập nhật và chốt báo cáo có bị trộn không?
- Ai chịu trách nhiệm khi một bước sai hoặc không thực hiện?

Không cần ghi mọi thao tác kỹ thuật ở tài liệu BA nếu không phục vụ câu hỏi. Nhưng một phép tính quan trọng phải có nguồn, lọc, đơn vị cùng cách đếm đủ để kiểm tra lại.

Nếu ba báo cáo cùng lấy một bản xuất, chúng không tạo ba nguồn độc lập. Nếu một trường đổi nghĩa ở nguồn, mọi nơi dẫn xuất có thể bị ảnh hưởng dù tên không đổi. Đây là lý do quản lý định nghĩa cùng phiên bản phải liên kết với dòng dữ liệu.

## 5. Chất lượng dữ liệu phải gắn mục đích

| Chiều chất lượng | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| Hợp lệ | Giá trị có đúng kiểu, khoảng và điều kiện đã xác nhận không? | Số tiền nguyên dương, không tự làm tròn phần lẻ. |
| Đầy đủ | Các trường/bản ghi cần cho mục đích có đủ không? | Phiếu đã bắt đầu xem xét phải có mốc đủ để đo theo nguồn xác nhận. |
| Duy nhất đúng nghĩa | Có nhiều bản đại diện cùng đối tượng hoặc sự kiện không? | Bản gửi lại không thành khoản hoàn/sự kiện nghiệp vụ mới. |
| Nhất quán | Các nguồn cùng định nghĩa/phạm vi có khớp không? | Lần phân đầu trong báo cáo khớp lịch sử tương ứng. |
| Chính xác theo căn cứ | Giá trị phản ánh đối tượng/sự kiện được xác minh đến mức nào? | Cấp thực tế được đối chiếu đúng phiếu và thời điểm. |
| Kịp thời | Dữ liệu có phù hợp mốc sử dụng và kỳ quyết định không? | Trạng thái trễ có được hiển thị giới hạn thay vì coi hiện thời? |
| Truy vết | Có nguồn và dấu vết đủ giải thích kết quả không? | Tính tổng hoàn từ giao dịch thành công gắn yêu cầu, không từ mọi thông điệp. |

Một tỷ lệ không rỗng cao chưa chứng minh dữ liệu đúng nghĩa. Một timestamp đủ định dạng có thể phản ánh mở danh sách thay vì bắt đầu xem xét. Một mã không trống có thể liên kết nhầm đơn. Chất lượng cần kiểm tra cả cấu trúc và ý nghĩa nghiệp vụ.

Ngưỡng chất lượng, kỳ đo và người chịu trách nhiệm phải được xác nhận theo tác động. Không tự coi “có vẻ đủ” là mức được phép dùng cho quyết định tiền hoặc thẩm quyền.

## 6. Xử lý nguồn mâu thuẫn và sai lệch

Một chuỗi có thể dùng:

1. Xác định khẳng định đang cần trả lời, phạm vi và thời điểm.
2. Giữ các nguồn cùng bản/phiên bản; không ghi đè trước khi hiểu khác biệt.
3. Kiểm tra định nghĩa, mã, đơn vị, thời điểm, phạm vi và dòng biến đổi.
4. Đối chiếu với người có quyền cùng hiểu biết phù hợp.
5. Ghi kết quả xác minh, quyết định sửa/giữ hoặc câu hỏi còn mở.
6. Cập nhật nguồn chính thức theo quyền, đồng bộ bản sao/dẫn xuất bị ảnh hưởng.
7. Kiểm tra lại và thông báo người đang sử dụng dữ liệu liên quan.

Mâu thuẫn có thể chỉ do hai câu hỏi khác nhau: cấp hiện tại đúng nhưng lần đầu sai; chứng từ hiện tại đủ nhưng lúc phân thiếu; sự kiện xảy ra trước nhưng nhận sau. Không chọn một nguồn “đúng” rồi xóa nguồn kia khi cả hai đang phản ánh hai thời điểm hợp lệ.

Nếu chưa có bằng chứng, báo giới hạn cùng tác động đến quyết định. Có thể dùng phần dữ liệu đủ căn cứ cho mục đích hẹp hơn, nhưng không tự gán 0, điền theo luồng chuẩn hoặc lấy mẫu thuận lợi rồi suy rộng.

## 7. Tình huống duyệt phiếu: chủ nguồn nào cho phép đo nào?

Dữ liệu giả lập, tiền tính bằng đồng Việt Nam:

1. Trong luồng nghiệp vụ, trước tiên tiền là **số nguyên dương**.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không tự làm tròn phần lẻ hoặc đổi 0. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc; đúng 20 triệu đủ chứng từ thuộc giám đốc. Phân công không tự chấp thuận khoản chi.

Ví dụ phân trách nhiệm dưới đây là **đề xuất cần xác nhận trong tổ chức**, không tự giao quyền cho một chức danh:

| Nội dung dữ liệu | Trách nhiệm nghiệp vụ cần xác định | Nguồn/đầu mối kỹ thuật cần xác minh |
|---|---|---|
| Quy tắc tiền/chứng từ/ngưỡng. | Chủ quy trình hoặc người được giao quyền chính sách. | Kho quy tắc/phiên bản, người triển khai cơ chế. |
| Số tiền/chứng từ lúc gửi và phân đầu. | Người tạo/xác nhận đầu vào theo quy trình, chủ miền dữ liệu. | Bản gửi/phiên bản, nguồn chứng từ và dấu vết thời điểm. |
| Lần phân đầu, lần sửa. | Chủ quy trình về ý nghĩa phân công; người thực hiện trong quyền. | Lịch sử phân công, mã liên kết và bản xử lý. |
| Mốc giao/bắt đầu xem xét. | Nghiệp vụ xác nhận ý nghĩa hành động cùng nguồn. | Người quản lý sự kiện/nhật ký, kiểm tra lúc thực tế ghi mốc. |
| Báo cáo. | Chủ kết quả và người theo dõi chịu trách nhiệm diễn giải/hành động. | Người tạo nguồn/tổng hợp, công thức và bản dữ liệu. |

Định nghĩa dùng trong bài:

```text
Chờ tại cấp duyệt = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  số phiếu đủ điều kiện được phân lần đầu sai cấp
  / tổng phiếu đủ điều kiện đã được phân cấp lần đầu × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ; mỗi phiếu tính lần phân đầu, sửa lại không xóa sai. Mẫu số bằng 0 thì chưa xác định tỷ lệ; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng. Phiếu còn chờ cần số lượng/tuổi ở mốc chốt, không gán chờ 0; đã bắt đầu nhưng thiếu mốc là vấn đề dữ liệu khác.

Mốc quyết định gồm xử lý, không thay bắt đầu xem xét. Chuẩn bị/bổ sung ngoài hàng đợi cần nguồn riêng nếu đo toàn hành trình. Nếu chủ dữ liệu chỉ xác nhận tệp có trường, vẫn cần ý nghĩa/độ đầy đủ; nếu chủ quy trình xác nhận ý nghĩa, vẫn cần kiểm tra nguồn có ghi đúng không.

## 8. Bối cảnh tích hợp và luồng tiền cần nguồn theo đối tượng

### Hoàn tiền

Đơn giả lập 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu độc lập đã thành công một lần, bản gửi lại không tạo khoản mới, tổng đúng **500.000 đồng**, phần giá trị chưa hoàn **400.000 đồng**.

Nguồn tổng tiền phải dựa vào giao dịch thành công độc lập có liên kết đúng đơn/yêu cầu. Bảng lần gửi có ba dòng không phải nguồn để cộng thành 700.000 đồng. Không khử trùng bằng số tiền, gộp theo tên khách hoặc sửa tổng thủ công để che mất dấu vết.

Cần xác nhận người có quyền về ý nghĩa hoàn thành công, nguồn kết quả tiền, mã yêu cầu, cách xử lý xung đột/gửi đồng thời và trách nhiệm đối soát. Đơn vị lưu dữ liệu kỹ thuật không tự có quyền tạo một khoản đảo khi phát hiện hoàn trùng; cần quy trình xử lý đúng thẩm quyền.

### API giao hàng

Đối soát theo mã vận đơn và mã sự kiện khi thông báo sai thứ tự, trùng hoặc thất lạc. Nguồn thông báo cho biết điều gì A đã nhận; nguồn tra cứu được xác nhận có thể cho biết sự kiện tồn tại trong phạm vi khác. Giữ thời điểm xảy ra/nhận, lượt tra cứu và kết quả đối chiếu.

Không cập nhật lùi chỉ vì bản đến sau, không đếm sự kiện gửi lại thành hoạt động mới và không tạo thông báo giả để lấp sự kiện thiếu. Khi cùng mã khác nội dung, cần nguồn/quyền xác nhận cùng lịch sử. Nếu không có nguồn tham chiếu đầy đủ, chưa biết chính xác mọi sự kiện bị thiếu chỉ từ chuỗi thông báo.

Hai bối cảnh độc lập với phiếu và với nhau. “Nguồn chuẩn” của tiền, trạng thái hoặc thông báo phải theo khẳng định, không chọn chung hệ thống đến sau hoặc hệ thống nội bộ cho mọi trường.

## 9. Bài thực hành: hiện tại đúng có làm lịch sử sai biến mất?

### Đề bài và trách nhiệm giả lập

Dùng quy tắc cùng phép đo mục 7. Tổ chức giả lập đã phân công:

- Chủ quy trình xác nhận quy tắc nghiệp vụ và ý nghĩa cấp phân/mốc xem xét, không tự thao tác mọi dữ liệu kỹ thuật.
- Người điều phối chất lượng theo dõi vấn đề, từ điển và phối hợp xác minh; không được tự xóa lịch sử hoặc ban hành chính sách.
- Đơn vị kỹ thuật quản lý nguồn, vận hành và quyền công cụ theo quyết định; không được tự đổi quy tắc.
- Người phân tích báo cáo sử dụng nguồn đúng định nghĩa, công bố giới hạn và báo sai lệch; không sửa nguồn để đạt chỉ số.

Nguồn giả lập của hai phiếu P1, P2:

| Mã nguồn | Dữ liệu/phạm vi đã được xác minh |
|---|---|
| S1 — bản gửi và điều kiện lúc phân đầu | P1: 20.000.000 đồng, đủ chứng từ; P2: 25.000.000 đồng, thiếu chứng từ. Cùng kỳ D1. |
| S2 — lịch sử phân công | P1 lúc 09:00 phân trưởng bộ phận lần đầu, 10:00 sửa sang giám đốc. P2 lúc 09:05 đã phân giám đốc. Mã phiếu/liên kết đã được đối chiếu. |
| S3 — màn hình hiện tại | P1 hiện giám đốc; P2 hiện đủ chứng từ vì đã bổ sung lúc 11:00. Không chứa đủ lịch sử đầu. |
| S4 — nguồn ghi mốc xác nhận đúng nghĩa | P1 được giao ở 09:00 và bắt đầu xem xét tại cấp phân đầu lúc 09:30; cùng ngày D1/múi giờ. Có quyết định lúc 10:30. Không có hai mốc đủ nghĩa của P2 trong bài. |
| S5 — trường có nhãn started_at | P1 ghi 09:10; nhóm kỹ thuật xác minh nó phát sinh khi mở danh sách, chưa phải thực sự bắt đầu xem xét. |

Đây là toàn bộ phiếu trong phạm vi mẫu này. P1 là phiếu đủ điều kiện duy nhất đã được phân đầu; P2 chưa đủ điều kiện tại phân đầu. Không có dữ liệu để suy rộng tỷ lệ toàn tổ chức hoặc nguyên nhân chờ.

Nguồn độc lập về giao hàng: W01/E03 “đã giao” xảy ra 12:00 được thông báo đến lúc 12:01 và gửi lại cùng nội dung lúc 12:03; W01/E02 “đang vận chuyển” xảy ra 11:00 nhưng đến 12:02. Nguồn tra cứu Q01 được xác nhận đầy đủ lúc 12:06 còn có W01/E01 xảy ra 10:00, chưa xuất hiện ở kênh thông báo đến 12:05. Chủ nghiệp vụ xác nhận E03 là trạng thái cuối trong ca này, không có đảo/hoàn trả khác.

Một đồng nghiệp đề nghị: “S3 mới nhất nên lấy nó làm chuẩn cho mọi phép đo, xóa S2 để tránh mâu thuẫn. Dùng S5 vì tên đã ghi started_at. Giao hàng cứ lấy bản nhận cuối và thêm một thông báo E01 giả cho đủ”.

Thực hiện:

1. Chọn nguồn cho điều kiện tại phân đầu, cấp phân đầu, cấp hiện tại, chứng từ hiện tại, mốc bắt đầu xem xét; giải thích theo câu hỏi thay vì chỉ xếp hệ thống.
2. Tính sai cấp và chờ của phạm vi dùng được; báo riêng lỗi P2, không dùng S3 để xóa lịch sử.
3. Phân biệt S2/S3 có thật sự mâu thuẫn hay đang phản ánh thời điểm khác; đánh giá tên trường S5.
4. Đối soát giao hàng, giữ rõ nguồn đã nhận với nguồn biết qua tra cứu; không tạo bản giả.
5. Lập ba hàng bảng quản trị dữ liệu gồm chủ trách nhiệm, nguồn, quyền/giới hạn, chất lượng và cách xử lý sai lệch. Những vai chưa được giao cần để mở có người xác nhận.
6. Viết các bước xử lý đề nghị của đồng nghiệp, cùng câu hỏi mở và người phối hợp; không tự xóa/sửa dữ liệu thật.
7. Nêu bằng chứng cần khi thay đầu mối nguồn hoặc thay ý nghĩa một trường để các báo cáo không tiếp tục dùng định nghĩa cũ.

Hãy tự chọn nguồn trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Nguồn theo từng khẳng định**

S1 cho số tiền/chứng từ tại phân đầu; S2 cho cấp phân đầu và lịch sử sửa; S3 cho cấp/chứng từ hiện tại, chưa thay được lịch sử. S4 phản ánh mốc thực sự bắt đầu xem xét đã được xác nhận. S5 ghi hành động mở danh sách, không đúng nghĩa chờ trong định nghĩa đang dùng dù tên là started_at.

S2 ghi P1 từng ở trưởng bộ phận và S3 ghi hiện giám đốc có thể cùng đúng ở hai thời điểm. P2 thiếu lúc phân đầu và đủ sau 11:00 cũng không phải cùng một khẳng định trái nhau. Không xóa nguồn cũ chỉ để giá trị hiện tại trông nhất quán.

**2. Chỉ số cùng sai lệch riêng**

```text
Phiếu đủ điều kiện đã phân đầu = P1 → 1
P1 đúng 20 triệu phải giám đốc nhưng phân đầu trưởng bộ phận → 1 sai
Tỷ lệ sai cấp trong mẫu = 1 / 1 × 100 = 100%

Chờ P1 tại lần phân đầu = 09:30 − 09:00 = 30 phút
```

P1 được sửa lúc 10:00 không xóa lỗi ban đầu. 09:10 từ S5 không cho chờ đúng; 10:30 là có quyết định, gồm cả xử lý, không thay bắt đầu xem xét. Không có đủ hai mốc của P2 để tính chờ.

P2 tiền hợp lệ nhưng thiếu chứng từ đáng lẽ trả bổ sung trước chọn cấp; đã phân giám đốc là lỗi lọt đầu vào báo riêng, không tính là đúng cấp hoặc đưa vào mẫu số sai cấp. Bổ sung lúc 11:00 không hợp thức hóa phân công lúc 09:05. Mẫu chỉ một phiếu đủ điều kiện không đại diện toàn hoạt động và không chứng minh nguyên nhân chờ.

**3. Giao hàng và lịch sử nguồn**

Có ba lần nhận thông báo nhưng chỉ hai sự kiện khác nhau qua kênh: W01/E03 và W01/E02. E03 nhận lại cùng nội dung không là lần giao mới; E02 xảy ra sớm nhưng nhận muộn, không làm lùi trạng thái cuối đã được xác nhận.

Q01 xác nhận E01 tồn tại và thiếu ở kênh thông báo đến mốc chốt. Khi dùng nguồn đó để đối soát, giữ nguồn Q01, không tạo lần nhận giả. Chưa có bằng chứng nguyên nhân thông báo thiếu. Mỗi nguồn có thể đúng về điều nó ghi nhận; cần nối chúng theo mã và thời điểm thay vì ép mọi dữ kiện vào một dòng cuối.

**4. Bảng quản trị minh họa**

Một hàng cho điều kiện/cấp phân đầu: chủ quy trình xác nhận nghĩa/quy tắc; nguồn S1/S2; đơn vị kỹ thuật và người điều phối phối hợp chất lượng; quyền sửa theo quyết định, giữ lịch sử, đối chiếu đúng mã cùng thời điểm. Không tự giao người điều phối quyền đổi giao dịch.

Một hàng cho mốc xem xét: nghiệp vụ cùng nguồn kỹ thuật xác nhận ý nghĩa; nguồn S4 cho mục đích hiện tại, S5 chỉ là mở danh sách; kiểm tra liên kết, thời gian và độ đầy đủ. Nếu cần tạo sự kiện mới, phân tích yêu cầu cùng người phụ trách, không đổi nhãn để che khác nghĩa.

Một hàng cho sự kiện giao hàng: chủ nghiệp vụ giao hàng xác nhận trạng thái/nguồn theo phân công cần có; thông báo và Q01 giữ riêng vai trò; đối soát cặp mã, thời điểm và bản trùng; xử lý thiếu/xung đột theo nguồn quyền. Các tên người/vai trò chưa có trong dữ kiện phải được xác nhận, không tự cho BA quyền quyết định cuối.

**5. Xử lý và cập nhật**

Giải thích câu hỏi/phạm vi từng nguồn, giữ bằng chứng, ghi sai lệch hoặc khác thời điểm. Không xóa S2, không dùng S5 sai nghĩa, không tạo E01 giả. Đưa vấn đề tới chủ nghiệp vụ/dữ liệu cùng kỹ thuật để sửa định nghĩa, cách lấy dữ liệu hoặc hành vi có căn cứ; cập nhật báo cáo cùng giới hạn và kiểm tra lại.

Khi thay đầu mối hoặc ý nghĩa trường, cần nguồn phân công/phiên bản, ngày hiệu lực, bảng ánh xạ/định nghĩa, danh sách báo cáo/yêu cầu bị ảnh hưởng, người tiếp nhận và bằng chứng đối chiếu sau thay. Giữ lịch sử để quyết định trước có thể được giải thích theo thông tin lúc đó, không làm như mọi người đã dùng định nghĩa mới từ đầu.

Quản trị dữ liệu có ích khi trách nhiệm, nguồn và quyền giúp người dùng trả lời đúng câu hỏi, tìm được căn cứ và xử lý sai lệch. Một tên người trong cột chủ sở hữu hoặc nhãn nguồn chuẩn chưa đủ nếu không có phạm vi, ý nghĩa cùng cách thực hiện được xác nhận.