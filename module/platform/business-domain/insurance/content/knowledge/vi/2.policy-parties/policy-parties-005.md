# Thiết lập nhiều người thụ hưởng và kiểm tra tỷ lệ phân chia

> Danh sách có ba người và tổng tỷ lệ bằng 100% vẫn có thể sai nếu chỉ định không đúng thẩm quyền, gắn nhầm quyền lợi hoặc áp dụng nhầm phiên bản. Phải xác định số tiền được chia trước, chọn đúng tập người thụ hưởng tại thời điểm liên quan, rồi mới phân bổ và kiểm soát khoản còn phải thanh toán cho từng người.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt bên mua, người được bảo hiểm, người thụ hưởng và người nhận tiền thay trong một hồ sơ có nhiều người liên quan.
- Mô tả một tập chỉ định theo hợp đồng, người được bảo hiểm, quyền lợi, thứ tự và khoảng hiệu lực.
- Kiểm tra danh tính, dòng trùng, tỷ lệ thiếu hoặc vượt, độ chính xác và ý nghĩa của trường hợp không ghi tỷ lệ.
- Tính phần tiền của từng người theo một quy tắc làm tròn có thể giải thích và bảo toàn tổng.
- Xử lý hồ sơ bổ sung, nộp trùng, nhiều quyền lợi dùng chung giới hạn và thanh toán theo nhiều đợt mà không nhân đôi nghĩa vụ.
- Xây dựng bộ dữ liệu nghiệm thu phân biệt lỗi nhập liệu, thiếu chứng cứ và ngoại lệ cần xác nhận chuyên môn.

Bài học dành cho phân tích nghiệp vụ, không hướng dẫn lựa chọn người thụ hưởng cho một gia đình cụ thể. Sản phẩm, số hợp đồng, nhân vật, thời điểm và số tiền trong các ví dụ đều giả định. Những quy tắc kỹ thuật được đặt riêng cho bài toán không phải quy định chung của mọi doanh nghiệp bảo hiểm.

## 1. Bắt đầu từ quyền lợi, không bắt đầu từ ô phần trăm

### 1.1. Bốn vai trò không được gộp

| Vai trò | Câu hỏi cần trả lời | Điều không được suy ra |
|---|---|---|
| Bên mua bảo hiểm | Ai giao kết và thực hiện các nghĩa vụ liên quan theo hợp đồng? | Người đóng phí luôn là người được nhận tiền |
| Người được bảo hiểm | Tính mạng, sức khỏe hoặc đối tượng của ai gắn với quyền lợi này? | Người được bảo hiểm luôn đồng thời là bên mua |
| Người thụ hưởng | Ai được chỉ định hoặc xác định để hưởng quyền lợi đang xét? | Có tên trong một quyền lợi thì hưởng mọi quyền lợi của hợp đồng |
| Người nhận tiền thay hoặc đại diện | Ai có căn cứ hợp lệ để thực hiện việc nhận, quản lý hoặc đại diện? | Tài khoản nhận tiền hoặc người nộp hồ sơ tự trở thành chủ thể hưởng phần tiền |

Một người có thể mang nhiều vai trò, nhưng hệ thống vẫn phải lưu ý nghĩa từng vai trò. Ví dụ, Hương là bên mua cho người được bảo hiểm Minh; Lan, An và Bình là ba người được chỉ định cho quyền lợi tử vong của Minh. Hương nộp hồ sơ không làm phát sinh phần thụ hưởng cho Hương.

Với quyền lợi hoàn trả chi phí điều trị, người nhận có thể được xác định bằng một điều khoản khác. Không lấy danh sách chia quyền lợi tử vong để mặc nhiên chia khoản hoàn trả viện phí. Cũng không chia một khoản hoàn lại phí hoặc giá trị hợp đồng theo danh sách tử vong nếu chưa có căn cứ áp dụng.

### 1.2. Thẩm quyền là điều kiện độc lập với tỷ lệ

Trong phạm vi hợp đồng nhân thọ, sức khỏe, cần đối chiếu Điều 41 của Luật Kinh doanh bảo hiểm: quyền chỉ định, yêu cầu đồng ý khi các vai trò không trùng, thủ tục thay đổi và xác nhận. Khoản 2 có cơ chế hưởng bằng nhau khi thứ tự hoặc tỷ lệ không được xác định. Hợp đồng nhóm có quy định riêng tại Điều 42; không mặc định người sử dụng lao động được chọn thay người tham gia. Đây là các căn cứ cần xác minh theo hồ sơ cụ thể, không phải phép kiểm tra số học. [Văn bản hợp nhất 31/VBHN-VPQH, Điều 41–42](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

Do đó, nên tách ít nhất hai kết luận:

- **Tỷ lệ nhất quán:** các phần chia được khai báo rõ và đạt quy tắc kiểm tra tương ứng.
- **Chỉ định đủ căn cứ áp dụng:** đúng người có quyền yêu cầu, đủ chấp thuận, đúng phạm vi và hiệu lực.

Kết luận thứ nhất không thay thế kết luận thứ hai. Nếu hồ sơ còn thiếu chứng cứ, cần ghi rõ điều đang chờ, không coi đó là quyết định từ chối toàn bộ quyền lợi.

### 1.3. Không phải một danh sách chung cho mọi khoản tiền

Định danh của một tập chỉ định nên trả lời được:

```text
Hợp đồng nào?
Người được bảo hiểm nào?
Quyền lợi hoặc nhóm quyền lợi nào?
Tầng/thứ tự nào, nếu sản phẩm có thiết kế đó?
Phiên bản nào, có hiệu lực trong khoảng nào?
Căn cứ yêu cầu, chấp thuận và xác nhận nào?
```

NAIC giải thích rằng một quyền lợi tử vong có thể chỉ định nhiều người và cần thể hiện phần của từng người. Tài liệu này thuộc bối cảnh Hoa Kỳ, chỉ dùng để tham khảo cách diễn đạt thông tin, không thay quy định áp dụng tại Việt Nam. [NAIC — Life Insurance, câu hỏi về nhiều người thụ hưởng](https://content.naic.org/consumer/life-insurance.htm).

## 2. Mô hình hóa một tập chỉ định có thể truy nguyên

### 2.1. Dữ liệu ở cấp tập và cấp người

Nên lưu thông tin chung một lần ở cấp tập chỉ định, sau đó gắn các dòng người thụ hưởng vào tập đó. Bảng dưới đây là thiết kế minh họa, không phải biểu mẫu bắt buộc.

| Cấp | Dữ liệu cần phân tích | Lý do |
|---|---|---|
| Tập chỉ định | Mã tập, hợp đồng, người được bảo hiểm, phạm vi quyền lợi | Không trộn phần chia của hai quyền lợi khác nhau |
| Tập chỉ định | Cơ chế chia: tỷ lệ rõ, bằng nhau theo căn cứ, hoặc thứ tự được xác nhận | Tránh để giá trị trống tự mang nhiều nghĩa |
| Tập chỉ định | Hiệu lực từ/đến, trạng thái, phiên bản thay thế | Chọn đúng lịch sử thay vì chỉ đọc bản mới nhất |
| Tập chỉ định | Yêu cầu gốc, chấp thuận liên quan, văn bản xác nhận | Giải thích vì sao tập được áp dụng |
| Dòng người | Mã chủ thể và thông tin nhận diện cần thiết | Phát hiện cùng người được nhập bằng hai cách |
| Dòng người | Quan hệ với người được bảo hiểm, nếu cần cho hồ sơ | Không dùng quan hệ thay cho danh tính |
| Dòng người | Tầng/thứ tự và phần chia thuộc cơ chế nào | Không cộng tỷ lệ của các nhóm loại trừ nhau |
| Dòng người | Trạng thái xác minh và vấn đề đang chờ | Không đồng nhất người đã có tên với người đã đủ điều kiện thanh toán |
| Thực hiện chi trả | Người nhận thực tế, tài khoản và căn cứ đại diện nếu có | Giữ nguyên người hưởng khi có người nhận thay hợp lệ |

Insurance Compact có một ví dụ chuẩn hồ sơ yêu cầu bảo hiểm lưu dữ liệu nhận diện người thụ hưởng; tài liệu cũng phân biệt nhóm chính và dự phòng trong một số cách diễn đạt. Đây là chuẩn thuộc phạm vi của tổ chức này ở Hoa Kỳ, không phải quy tắc mặc định cho mọi sản phẩm Việt Nam. [Individual Life Insurance Application Standards, mục F](https://www.insurancecompact.org/standards/record-adopted-standards/individual-life-insurance-application-standards).

Không sao chép tất cả trường trong một mẫu nước ngoài vào biểu mẫu trong nước. Chỉ thu thập thông tin có mục đích nghiệp vụ và căn cứ xử lý phù hợp; bài học không cần số định danh hoặc tài khoản của người thật.

### 2.2. Phân biệt nhóm chia đồng thời với thứ tự dự phòng

Một nhóm chia đồng thời có thể gồm Lan 50%, An 30%, Bình 20%. Nếu cả nhóm đủ điều kiện theo căn cứ đã chốt, họ cùng chia số tiền thuộc nhóm.

Một nhóm dự phòng, nếu sản phẩm có, chỉ được xét khi xảy ra điều kiện kích hoạt tương ứng. Nhóm chính có tổng 100% và nhóm dự phòng có tổng 100% không có nghĩa là hợp đồng đã cam kết trả 200%.

Phải ghi rõ:

- Đơn vị mà 100% đại diện: toàn bộ một khoản quyền lợi hay một phần thuộc nhóm?
- Khi nào xét nhóm sau?
- Nếu chỉ một người của nhóm trước không còn đủ điều kiện, xử lý phần đó thế nào?
- Có điều khoản về người thay thế, phân bổ lại hoặc nhánh cần xác minh riêng không?

Bài này không đặt ra đáp án chung cho nhánh dự phòng. Không được tự xóa một người rồi chuẩn hóa phần còn lại lên 100%, hoặc tự đưa phần đó cho người đứng sau trên màn hình.

### 2.3. Dòng trùng khác người cùng tên

Hai người cùng họ tên không nhất thiết là một người. Ngược lại, một người có thể xuất hiện qua tên có dấu, tên không dấu hoặc giấy tờ đã được cập nhật.

Kiểm tra cần kết hợp định danh chủ thể đã xác minh, dữ liệu nguồn và dấu vết thay đổi. Nếu cùng chủ thể xuất hiện hai lần trong một nhóm, phải xem đây là lỗi nhập, hai chỉ định có phạm vi khác nhau, hay ý định chia thực sự cần xác nhận. Không âm thầm gộp 20% và 30% thành 50% rồi coi hồ sơ đã được khách hàng xác nhận.

Một tập có ba dòng nhưng chỉ có hai người thực sự cũng không được áp dụng cơ chế “chia đều ba người” chỉ vì có ba bản ghi.

## 3. Kiểm tra tỷ lệ theo đúng cơ chế được xác định

### 3.1. Thứ tự kiểm tra

Đối với một cơ chế khai báo tỷ lệ rõ và yêu cầu phân bổ toàn bộ một khoản, có thể tổ chức kiểm tra theo thứ tự:

1. Xác định đúng nhóm được phép chia khoản tiền.
2. Nhận diện từng chủ thể và loại trùng trong phạm vi đã xác minh.
3. Kiểm tra mỗi giá trị có thực sự là tỷ lệ, đúng đơn vị và đúng định dạng.
4. Kiểm tra phạm vi giá trị, độ chính xác được sản phẩm hỗ trợ.
5. Tính tổng chính xác, không dùng số đã làm tròn chỉ để hiển thị.
6. Kiểm tra thẩm quyền, chứng cứ và hiệu lực của toàn bộ tập.
7. Chỉ sau đó mới tính thử phần tiền và xin xác nhận nội dung.

Một thông báo “tổng khác 100%” quá chung có thể che lỗi nhập 0,5 thay cho 50%, hoặc chỉ ra một trường chưa nhập. Thông báo cần nêu dòng và ý nghĩa cần sửa.

### 3.2. Dùng biểu diễn chính xác, không chữa bằng sai số tùy ý

Giả định biểu mẫu của sản phẩm minh họa nhận tỷ lệ theo phần trăm với tối đa hai chữ số thập phân. Có thể biểu diễn 50,25% bằng số nguyên 5.025 đơn vị một phần mười nghìn của toàn bộ khoản; cả nhóm phải đạt 10.000 đơn vị.

| Đầu vào | Biểu diễn sau chuẩn hóa cú pháp | Kết quả kiểm tra trong sản phẩm minh họa |
|---|---:|---|
| 50%; 30%; 20% | 5.000; 3.000; 2.000 | Tổng 10.000, đạt phần số học |
| 33,33%; 33,33%; 33,34% | 3.333; 3.333; 3.334 | Tổng 10.000 |
| 33,33%; 33,33%; 33,33% | 3.333; 3.333; 3.333 | Tổng 9.999, thiếu 0,01 điểm phần trăm |
| 60%; 25%; 20% | 6.000; 2.500; 2.000 | Tổng 10.500, vượt 5 điểm phần trăm |
| 50%; trống; 50% | Có một giá trị chưa xác định | Không tự thay giá trị trống bằng 0 |
| 50%; -10%; 60% | Tổng số học có thể là 100% | Vẫn không hợp lệ vì có phần âm |

“Thiếu 0,01 điểm phần trăm” khác “thiếu 0,01% của tỷ lệ đã nhập”. Cách diễn đạt rõ giúp tránh việc người dùng sửa sai đơn vị.

Không chấp nhận bộ 99,99% chỉ vì “gần 100%”. Nếu hệ thống có cơ chế chia đều ba người, hãy lưu ý nghĩa chia đều chính xác, không biến nó thành ba tỷ lệ 33,33% rồi mất phần lẻ. Nếu chọn cơ chế phần trăm rõ, cần người có quyền xác nhận phần chia chính xác như 33,33/33,33/33,34; không tự chọn người nhận thêm.

### 3.3. Phân biệt không ghi tỷ lệ với ghi tỷ lệ sai

| Tình huống | Điều cần kết luận | Không được tự làm |
|---|---|---|
| Có người thụ hưởng hợp lệ nhưng không xác định thứ tự hoặc tỷ lệ | Xác minh và áp dụng cơ chế bằng nhau khi đúng trường hợp có căn cứ | Coi luôn là hồ sơ vô hiệu chỉ vì trường phần trăm rỗng |
| Có các tỷ lệ rõ nhưng tổng 90% | Làm rõ 10% chưa được phân bổ | Tự chia phần thiếu cho người đầu tiên |
| Một dòng 40%, hai dòng còn trống | Có dữ liệu chưa rõ hoặc chưa hoàn tất | Tự chia đều 60% còn lại nếu chưa có căn cứ |
| Tổng 100% nhưng người được thêm chưa có xác nhận cần thiết | Phần số học đạt, phần hồ sơ chưa đủ | Cho rằng đạt 100% là đã hoàn tất thay đổi |
| Danh sách chưa xác minh được chủ thể | Còn vấn đề danh tính hoặc hiệu lực | Chia đều theo số dòng hoặc số người đến nộp hồ sơ |

Phân tích cần giữ cả **căn cứ chia** và **kết quả số**. Giá trị 50/50 có thể đến từ một chỉ định rõ, hoặc từ cơ chế chia đều đã được xác định đúng. Hai trường hợp có cùng phép tính nhưng khác bằng chứng và cách giải thích.

### 3.4. Tỷ lệ bằng 0 và dòng dự thảo

Trong thiết kế minh họa, các dòng có tỷ lệ rõ phải lớn hơn 0 và không quá 100; người bị loại khỏi tập mới được thể hiện bằng trạng thái lịch sử, không bằng một dòng “0%” đang có hiệu lực. Đây là lựa chọn thiết kế của ví dụ, không phải quy định chung của pháp luật.

Nếu hệ thống thật cho phép 0%, cần đặc tả chính xác ý nghĩa, cách hiển thị và tác động khi không có tỷ lệ. Không được để một dòng 0% vừa bị coi là không tham gia khi tính tiền, vừa được tính là một người khi chuyển sang chia đều.

## 4. Lịch sử chỉ định phải đi cùng lịch sử hợp đồng

### 4.1. Tách ngày nhận yêu cầu, ngày xác nhận và ngày hiệu lực

Một yêu cầu đổi tỷ lệ chưa được xác nhận không phải bản thay thế tự động. Cần lưu:

- Nội dung trước và sau thay đổi.
- Ai có quyền yêu cầu và những đồng ý cần thiết.
- Ngày tiếp nhận, ngày hoàn tất xác minh, ngày có xác nhận.
- Hiệu lực được xác định theo căn cứ áp dụng.
- Phạm vi quyền lợi và người được bảo hiểm chịu tác động.

Không dùng ngày nhập lại dữ liệu làm ngày hiệu lực mặc định. Với tình huống hồ sơ thật thiếu căn cứ hoặc có tranh chấp về thời điểm, chuyển xác minh theo thẩm quyền; không tự chọn bên có tỷ lệ cao hơn.

### 4.2. Đọc lại theo ngày sự kiện, không theo ngày xử lý

Để giải quyết một quyền lợi, cần ghép hai loại lịch sử:

- Phiên bản hợp đồng/quyền lợi dùng để xác định phạm vi, cách tính, khấu trừ, giới hạn và số tiền được chia.
- Phiên bản chỉ định người thụ hưởng liên quan đến sự kiện theo căn cứ đã xác minh.

Trong ví dụ sau, quy tắc ngày áp dụng được nêu rõ trong dữ kiện. Không suy rằng tất cả sản phẩm hoặc mọi loại thay đổi đều có cùng cơ chế.

```mermaid
flowchart TD
    A["Nhận chỉ định hoặc yêu cầu thay đổi"] --> B["Xác minh chủ thể và thẩm quyền"]
    B --> C["Khóa hợp đồng, người được bảo hiểm và quyền lợi"]
    C --> D{"Cơ chế chia đã rõ?"}
    D -->|"Chưa"| E["Làm rõ chứng cứ và căn cứ áp dụng"]
    E --> C
    D -->|"Rõ"| F["Kiểm tra dòng trùng tỷ lệ và tổng"]
    F --> G["Xác nhận và lưu phiên bản có hiệu lực"]
    G --> H["Chọn phiên bản liên quan khi có sự kiện"]
    H --> I["Xác định số tiền chung được phân bổ"]
    I --> J["Tính phần tiền và kiểm tổng sau làm tròn"]
    J --> K["Duyệt từng khoản và kiểm soát thanh toán"]
    K --> L["Đối soát và giữ dấu vết quyết định"]
```

Một danh sách đúng hôm nay không được ghi đè dữ liệu cần giải thích cho quyết định trước đây. Thay đổi thông tin tài khoản nhận tiền cũng không tự làm thay đổi tỷ lệ hoặc quyền thụ hưởng.

## 5. Tính tiền sau khi đã xác định tổng quyền lợi

### 5.1. Xác định đúng tổng khoản tiền đem chia

Gọi B là **tổng khoản quyền lợi đã được xác định để phân chia cho nhóm đang xét**, không mặc nhiên là số tiền bảo hiểm niêm yết trên hợp đồng.

Nếu sản phẩm có khấu trừ, giới hạn riêng, quyền lợi đã chi hoặc hạn mức dùng chung, phải xử lý các yếu tố đó theo đúng điều khoản trước khi có B. Với sản phẩm không áp dụng khấu trừ cho khoản đang xét, không tự thêm khấu trừ chỉ vì công thức mẫu khác có nó.

Với tỷ lệ rõ p_i và tổng p_i = 100%:

```text
Phần lý thuyết của người i = B × p_i / 100
Tổng phần lý thuyết = B
```

Nếu chia đều chính xác n người đủ căn cứ, phần lý thuyết của mỗi người là B/n. Không cần ép 1/3 thành 33,33% trong dữ liệu tính toán.

### 5.2. Làm tròn phải bảo toàn tổng và có thể tái hiện

Giả định sản phẩm minh họa thanh toán số nguyên đồng. Nhóm đã phê duyệt quy tắc sau để phân bổ phần lẻ:

1. Tính phần lý thuyết chính xác của từng người.
2. Lấy phần nguyên không vượt phần lý thuyết của từng khoản.
3. Tính số đồng còn thiếu so với B.
4. Phân lần lượt mỗi đồng còn thiếu cho người có phần lẻ lớn hơn.
5. Nếu phần lẻ bằng nhau, dùng thứ tự ổn định đã xác nhận trong tập chỉ định, không dùng thứ tự đến nộp hồ sơ.
6. Lưu cả giá trị trước làm tròn, phần lẻ và kết quả.

Đây là quy tắc đặt cho bài học, không phải mặc định pháp lý. Dự án thật phải xác nhận đơn vị tiền và cách phân bổ phần lẻ trước khi áp dụng.

Ví dụ B = **1.000.003 đồng**, tỷ lệ 50/30/20:

| Người | Tỷ lệ | Phần lý thuyết | Phần nguyên | Phần lẻ |
|---|---:|---:|---:|---:|
| Lan | 50% | 500.001,5 | 500.001 | 0,5 |
| An | 30% | 300.000,9 | 300.000 | 0,9 |
| Bình | 20% | 200.000,6 | 200.000 | 0,6 |
| Tổng | 100% | 1.000.003 | 1.000.001 | 2,0 |

Còn 2 đồng nên An và Bình nhận thêm mỗi người 1 đồng. Kết quả là **500.001; 300.001; 200.001**, tổng đúng **1.000.003 đồng**.

Nếu làm tròn độc lập từng khoản lên số gần nhất, ba kết quả sẽ là 500.002; 300.001; 200.001, tổng 1.000.004. Chênh một đồng cũng là sai bất biến tổng, không phải khoản tiền mới do hợp đồng cam kết.

### 5.3. Phần được hưởng khác phần còn phải trả

Cần có ít nhất ba đại lượng theo từng người, quyền lợi và quyết định:

- Tổng phần được hưởng theo quyết định hiện hành.
- Tổng đã thanh toán thành công và được đối soát.
- Phần còn phải trả hoặc phần cần điều chỉnh.

Một lệnh chuyển tiền thất bại không đồng nghĩa nghĩa vụ đã được thanh toán; nhưng cũng không được tạo một nghĩa vụ mới khi thử lại. Khi quyết định thay đổi, so sánh kết quả phân bổ tổng mới với trạng thái đã thực hiện, không phân bổ lại toàn bộ từ đầu rồi chi thêm.

Nếu tổng phần mới thấp hơn khoản đã chi cho một người, không được lấy 0 để xóa mất vấn đề. Cần ghi phần chênh lệch giảm và xử lý điều chỉnh theo căn cứ, thẩm quyền; bài này không tự đặt quy tắc thu hồi tiền.

## 6. Ví dụ hoàn chỉnh: ba người thụ hưởng, hai phiên bản và một giới hạn chung

### 6.1. Dữ kiện và quy tắc giả định

Sản phẩm học tập `NT-CS01` có hợp đồng `HD-071`:

- Hương là bên mua; Minh là người được bảo hiểm.
- Lan, An và Bình là ba người trưởng thành được chỉ định hợp lệ cho nhóm quyền lợi đang xét. Hồ sơ nhận diện và quyền nhận của cả ba đã được xác minh.
- Phiên bản V1 có hiệu lực từ 01/01/2027 đến trước 01/07/2027: Lan 50%, An 30%, Bình 20%.
- V2 được xác nhận hợp lệ trước 01/07/2027, chỉ áp dụng cho sự kiện từ 01/07/2027: Lan 40%, An 35%, Bình 25%; không hồi tố.
- Theo điều khoản giả định, các quyền lợi QL1 và QL2 cùng dùng giới hạn **1.500.000 đồng** cho một sự kiện của Minh trong V1. Không có khấu trừ trong hai khoản của bài toán.
- QL1 có phần cơ bản 1.000.003 đồng và phần tăng thêm 200.004 đồng nếu có đủ bằng chứng đáp ứng điều kiện giả định đã nêu trong hợp đồng.
- QL2 là quyền lợi bổ sung với số tiền đủ điều kiện trước giới hạn chung là 400.000 đồng.
- Cả QL1 và QL2 chia theo cùng tập chỉ định liên quan. Quy tắc làm tròn là mục 5.2.
- Thứ tự giải quyết đã được xác nhận cho ca này: chốt toàn bộ QL1, rồi phân bổ phần giới hạn còn lại cho QL2. Trước QL1 không có khoản đã chi hoặc giữ chỗ nào trong giới hạn chung.
- V2 không làm thay đổi giới hạn áp dụng cho sự kiện thuộc V1.

Những con số lẻ cố ý giúp người học nhìn thấy lỗi làm tròn. Đây không phải bảng quyền lợi của một sản phẩm đang bán.

Sự kiện xảy ra ngày **20/06/2027**. Hồ sơ `HS-01` đến ngày **05/07/2027**. Ban đầu chỉ đủ căn cứ chốt phần cơ bản của QL1; phần tăng thêm vẫn đang chờ chứng cứ. Ngày **15/07/2027**, chứng cứ bổ sung được kiểm chứng, xác nhận đủ điều kiện cho phần tăng thêm. QL2 được giải quyết sau quyết định cuối của QL1, đúng thứ tự giả định.

Không coi phần tăng thêm là phát sinh do “nộp thêm giấy”. Nó phát sinh từ điều kiện quyền lợi đã tồn tại trong hợp đồng và chỉ được xác nhận sau khi có chứng cứ.

### 6.2. Quyết định lần đầu và phân bổ

Sự kiện 20/06 thuộc V1. Ngày nhận hồ sơ trong tháng 7 không làm đổi tỷ lệ sang V2.

Ở lần đầu:

```text
QL1 đã đủ căn cứ = 1.000.003
Giới hạn chung còn trước QL1 = 1.500.000
B1 = min(1.000.003, 1.500.000) = 1.000.003 đồng
```

Áp dụng kết quả mục 5.2:

| Người | Tổng phần được hưởng lần đầu | Giả định đã chi thành công | Còn phải trả lần đầu |
|---|---:|---:|---:|
| Lan | 500.001 | 500.001 | 0 |
| An | 300.001 | 300.001 | 0 |
| Bình | 200.001 | 200.001 | 0 |
| Tổng | 1.000.003 | 1.000.003 | 0 |

Sau đối soát, giới hạn chung còn **499.997 đồng**. Khoản đang chờ xác minh không được ghi nhận là đã chi. Nếu sản phẩm có giữ chỗ cho khoản chờ, phải đặc tả riêng; ca này đã giả định không có giữ chỗ khác.

### 6.3. Hồ sơ bổ sung làm đổi tổng QL1, không tạo lại hạn mức

Sau khi kiểm chứng phần tăng thêm:

```text
Tổng QL1 đủ điều kiện = 1.000.003 + 200.004 = 1.200.007
Khả năng cấp cho toàn bộ QL1 = 1.500.000
Tổng QL1 được duyệt sau bổ sung = 1.200.007 đồng
```

Phải tính tổng QL1 trước, rồi đối chiếu phần đã chi cho chính QL1. Không lấy 499.997 làm trần tổng QL1 rồi trừ tiếp 1.000.003 đã trả; cách đó đã tính ảnh hưởng của khoản chi cũ hai lần.

Phân bổ tổng mới:

| Người | Phần lý thuyết tổng mới | Tổng sau quy tắc làm tròn | Đã chi lần đầu | Chi bổ sung |
|---|---:|---:|---:|---:|
| Lan | 600.003,5 | 600.004 | 500.001 | 100.003 |
| An | 360.002,1 | 360.002 | 300.001 | 60.001 |
| Bình | 240.001,4 | 240.001 | 200.001 | 40.000 |
| Tổng | 1.200.007 | 1.200.007 | 1.000.003 | 200.004 |

Phần nguyên tổng mới thiếu 1 đồng; Lan có phần lẻ cao nhất nên được phân đồng đó theo quy tắc giả định.

Nếu đem 200.004 đồng chi bổ sung đi chia độc lập rồi làm tròn, kết quả có thể không khớp chênh lệch của các tổng đã làm tròn. Vì vậy hệ thống cần cùng một phương pháp và lưu lịch sử, không phân bổ mỗi đợt như một quyền lợi không liên quan.

### 6.4. QL2 sử dụng phần giới hạn còn lại

Sau khi QL1 được thanh toán đầy đủ:

```text
Giới hạn còn cho QL2 = 1.500.000 - 1.200.007 = 299.993
QL2 đủ điều kiện trước giới hạn = 400.000
B2 = min(400.000, 299.993) = 299.993 đồng
```

QL2 không có thêm một giới hạn 1.500.000 riêng cho mỗi người thụ hưởng hoặc mỗi mã hồ sơ.

| Người | Phần lý thuyết QL2 | Kết quả QL2 sau làm tròn | Tổng QL1 + QL2 |
|---|---:|---:|---:|
| Lan | 149.996,5 | 149.996 | 750.000 |
| An | 89.997,9 | 89.998 | 450.000 |
| Bình | 59.998,6 | 59.999 | 300.000 |
| Tổng | 299.993 | 299.993 | 1.500.000 |

Khi phân bổ QL2, hai đồng còn lại thuộc An và Bình do phần lẻ lớn hơn. Tổng đã chi trên giới hạn chung đạt 1.500.000 đồng, phần còn lại bằng 0. Phần 100.007 của QL2 vượt giới hạn không được chuyển thành một khoản “còn phải trả” chỉ vì người thụ hưởng nộp hồ sơ riêng; cần giải thích bằng căn cứ giới hạn của sản phẩm giả định.

### 6.5. Chống yêu cầu trùng và chi trùng

Giả sử Lan nộp lại hồ sơ qua ứng dụng, An gửi một bản khác qua đại lý và hệ thống nhận hai mã tiếp nhận mới. Trước khi phát sinh quyết định cần đối chiếu hợp đồng, Minh, sự kiện, quyền lợi và hồ sơ gốc.

- Đây có thể là các lần tiếp nhận của cùng một nghĩa vụ, không phải hai lần phát sinh QL1.
- Lan và An nộp hồ sơ khác nhau không tạo hai giới hạn sự kiện.
- Chứng cứ tăng thêm đã được dùng chỉ được tính một lần, dù tập tin được đổi tên.
- Quyết định bổ sung phải lưu rõ bản đã thay thế, số đã chi và chênh lệch từng người.
- Thử lại lệnh chuyển tiền cần liên kết khoản phải trả ban đầu và kiểm tra kết quả trước đó, không tạo lệnh trả trọn tổng mới.

Nếu một người chưa hoàn tất xác minh tài khoản, không tự chia phần của họ cho hai người còn lại. Khả năng chi riêng phần đã đủ điều kiện cần được xác định theo quy trình và căn cứ áp dụng; không biến khó khăn thanh toán thành sửa đổi quyền thụ hưởng.

### 6.6. Những điểm phân tích và nhánh biên

1. **Phạm vi:** cùng ba người không có nghĩa mọi quyền lợi đều dùng cùng tỷ lệ; ví dụ chỉ kết luận như vậy vì dữ kiện nói rõ.
2. **Thời gian:** phải giữ V1 cho sự kiện 20/06. V2 không được áp vào hồ sơ cũ vì ngày xử lý đã sang tháng 7.
3. **Hai tầng tính:** xác định B ở cấp quyền lợi/giới hạn, sau đó mới chia B; không chia số tiền tối đa cho từng người rồi cấp giới hạn riêng.
4. **Lịch sử:** tổng mới và khoản tăng thêm không phải một đại lượng; cần đối chiếu với tiền đã chi cho từng người.
5. **Bảo toàn:** phần chia, tổng tiền đã trả và dữ liệu sử dụng giới hạn phải đối soát được mà không cộng lại cùng một khoản.

Nhánh biên độc lập: nếu hồ sơ cho thấy một người không đủ điều kiện hưởng hoặc có tranh chấp chỉ định, không dùng công thức chuẩn hóa hai người còn lại để kết luận. Cần giữ dữ liệu nguồn, đánh dấu phần cần xác minh và chuyển đúng thẩm quyền. Bài toán số học chỉ tiếp tục khi đã chốt được tập người và cơ chế áp dụng.

Nhánh khác: nếu QL2 đã được cấp giữ chỗ trước khi bổ sung QL1, dữ kiện về thứ tự và số khả dụng đã khác ca chính. Phải xét quy tắc giữ chỗ, điều chỉnh và ưu tiên thực tế; không tái dùng bảng 299.993 mà không kiểm tra.


### 6.7. Sản phẩm bàn giao: bộ tiêu chí nghiệm thu đầu-cuối

Bảng này chốt kết quả kiểm thử cho chính ca `HD-071`, không đặt thêm quy tắc pháp lý hoặc thay đổi cách chia đã được xác nhận. Các giá trị tiền tính bằng đồng. Bằng chứng đạt phải gồm phiên bản nguồn, quyết định, phân bổ từng người và trạng thái thanh toán; chỉ thông báo “xử lý thành công” là chưa đủ.

| Mã | Cho trước — Given | Khi — When | Thì — Then: đầu ra phải kiểm chứng được |
|---|---|---|---|
| AC-01 | Đang thiết lập một tập tỷ lệ rõ cho sản phẩm có độ chính xác hai chữ số và tổng đúng 100%; danh tính đã rõ | Nhập ba phần 33,33/33,33/33,33 | Ghi thiếu 0,01 điểm phần trăm, không tự bù cho Bình và chưa xác nhận tập mới. Đây là ca kiểm tra nhập liệu độc lập, không thay tập V1 của hồ sơ chính. |
| AC-02 | Sự kiện của Minh là 20/06/2027; V2 chỉ áp dụng từ 01/07 và không hồi tố | Tiếp nhận HS-01 ngày 05/07 | Chọn V1 và 50/30/20 cho cả hai quyền lợi theo phạm vi đã chốt; lưu ngày sự kiện, mã phiên bản và căn cứ, không dùng 40/35/25 vì ngày tiếp nhận mới hơn. |
| AC-03 | QL1 ban đầu đủ điều kiện 1.000.003; không có chi hoặc giữ chỗ khác | Duyệt rồi hoàn tất chi lần đầu | Phân Lan 500.001, An 300.001, Bình 200.001; tổng bằng 1.000.003. Sau đối soát chỉ còn 499.997 trong giới hạn chung. Không ghi phần tăng đang thiếu chứng cứ thành tiền đã chi. |
| AC-04 | Đã trả lần đầu đúng AC-03; chứng cứ ngày 15/07 xác nhận phần tăng 200.004, QL2 chưa dùng giới hạn | Thay thế quyết định QL1 bằng tổng 1.200.007 | Tổng phần mới là 600.004/360.002/240.001; khoản tăng phải trả là 100.003/60.001/40.000, tổng 200.004. Lưu liên kết quyết định cũ–mới; không cấp lại toàn bộ tổng và không khấu trừ khoản cũ hai lần. |
| AC-05 | QL1 đã trả đủ 1.200.007; QL2 đủ điều kiện trước giới hạn là 400.000 | Duyệt QL2 sau QL1 theo thứ tự giả định | Chỉ duyệt 299.993; phân Lan 149.996, An 89.998, Bình 59.999. Tổng cả QL1–QL2 là 1.500.000; không tạo khoản nợ 100.007 vượt giới hạn và không cấp hạn mức riêng cho mỗi người. |
| AC-06 | Chứng cứ tăng QL1 đã tính; Lan gửi lại qua ứng dụng và An gửi qua đại lý | Nhận thêm hai mã tiếp nhận | Liên kết các lần gửi với hồ sơ gốc sau xác minh; giữ nguyên tổng đã duyệt và mức sử dụng. Mã tiếp nhận mới không chứng minh có sự kiện hay khoản quyền lợi mới. |
| AC-07 | Khoản tăng cho An là 60.001 và đã xác nhận chuyển thành công | Nhận lại cùng yêu cầu thực hiện thanh toán | Gắn với cùng khoản phải trả và kết quả trước đó; không chuyển thêm 60.001, không trừ giới hạn thêm. Nếu kết quả trước chưa rõ thì xác minh/đối soát trước, không coi “chưa rõ” là “thất bại”. |
| AC-08 | Trong nhánh độc lập sau quyết định bổ sung, tài khoản của Lan chưa được xác minh; phần tăng của Lan là 100.003 | Chuẩn bị thực hiện đợt chi | Giữ nguyên quyền hưởng và nghĩa vụ của Lan; phân loại phần chưa đủ điều kiện thanh toán theo quy trình. Không chuyển 100.003 cho An/Bình hoặc giải phóng hạn mức chỉ do chưa chuyển được tiền. |

AC-07 và AC-08 là kiểm thử thực hiện thanh toán, không cộng thêm quyền lợi vào ca chính. Nếu thay đổi thứ tự cấp hạn mức hoặc có quyết định giảm, phải tạo nhánh dữ liệu khác và đối chiếu lại số thực trả; không tái dùng bảng kết quả như một công thức chung cho mọi hồ sơ.

## 7. Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ kiểm tổng tỷ lệ 100% | Áp dụng một chỉ định chưa đúng thẩm quyền hoặc chưa có hiệu lực | Tách kết quả số học và kết quả xác minh hồ sơ |
| Tự chia đều mọi dòng trống | Đánh đồng trường hợp không xác định tỷ lệ với hồ sơ nhập dở | Xác minh cơ chế và căn cứ; lưu rõ lý do chia đều |
| Chấp nhận 99,99% vì gần đúng | Thiếu phần chia và khó đối soát tiền | Dùng số chính xác; làm rõ phần thiếu, không tự bù |
| Cộng tỷ lệ nhóm chính và nhóm dự phòng | Báo vượt 100% giả hoặc tạo quyền lợi 200% | Kiểm tổng trong đúng nhóm và điều kiện kích hoạt |
| Gộp người cùng tên hoặc bỏ qua người nhập trùng | Sai tập chủ thể, sai số người khi chia đều | Đối chiếu danh tính đã xác minh trong đúng phạm vi |
| Dùng danh sách mới nhất cho mọi sự kiện | Trả sai người hoặc sai phần lịch sử | Giữ phiên bản và chốt căn cứ tại thời điểm liên quan |
| Chia số tiền bảo hiểm danh nghĩa trước khi xét giới hạn | Tổng chi vượt trách nhiệm hoặc hạn mức chung | Xác định B đã đủ căn cứ trước khi chia |
| Làm tròn độc lập hoặc tự bù cho người đầu tiên | Tổng phần khác B, người nhận phần lẻ phụ thuộc thứ tự màn hình | Dùng quy tắc phân phần lẻ đã phê duyệt và lưu dấu vết |
| Chia lại toàn bộ sau mỗi lần bổ sung | Trả lại số tiền đã thanh toán | So sánh tổng phân bổ mới với số thực trả theo từng người |
| Đổi tài khoản nhận thành đổi người thụ hưởng | Làm sai quyền hưởng hoặc lịch sử chỉ định | Tách thông tin thanh toán, đại diện và chỉ định |

## 8. Bài thực hành

Mỗi bài là một ca độc lập, không cộng dữ kiện vào giới hạn của tình huống chính.

### Bài 1: Kiểm tra một tập tỷ lệ

Một sản phẩm giả định yêu cầu tỷ lệ rõ lớn hơn 0, tối đa hai chữ số thập phân và tổng đúng 100% trong một nhóm. Danh tính và thẩm quyền của các tập dưới đây đã được kiểm tra:

- Tập A: 40%; 35%; 25%.
- Tập B: 33,33%; 33,33%; 33,33%.
- Tập C: 60%; 25%; 20%.
- Tập D: 50%; trống; 50%.
- Tập E: 50%; -10%; 60%.

Cho biết tập nào đạt phần số học; với mỗi tập còn lại, nêu vấn đề và hành vi không được tự động làm. Sau đó giải thích vì sao D khác một hồ sơ hợp lệ hoàn toàn không xác định thứ tự hoặc tỷ lệ và đã được xác nhận thuộc cơ chế chia đều.

### Bài 2: Làm tròn chia đều

Trong ca riêng, ba người đã đủ căn cứ hưởng bằng nhau một khoản **100.001 đồng**. Cơ chế là chia đều chính xác, không phải ba tỷ lệ 33,33%. Đơn vị thanh toán là 1 đồng. Sau khi lấy phần nguyên, các phần lẻ bằng nhau; quy tắc đã được xác nhận ưu tiên theo thứ tự ổn định An, Bình, Chi.

Tính phần của ba người, kiểm tổng và giải thích vì sao không cần yêu cầu sửa chỉ định thành ba tỷ lệ phần trăm có hai chữ số.

### Bài 3: Chọn phiên bản trước khi chia

Một ca riêng có QL1 được xác nhận đủ điều kiện **2.000.000 đồng**, không có khấu trừ, giới hạn không bị thiếu và chưa chi đồng nào. V1 áp dụng cho sự kiện trước 01/07/2027: Lan 60%, An 40%. V2 được xác nhận hợp lệ, áp dụng cho sự kiện từ 01/07/2027 và không hồi tố: Lan 25%, An 75%.

Sự kiện ngày 30/06/2027, hồ sơ tiếp nhận ngày 10/07/2027. Tính số tiền mỗi người và nêu hai bằng chứng thời gian cần lưu. Nếu ngày sự kiện chưa được xác minh, việc nào chưa đủ căn cứ để tự động chốt?

### Bài 4: Bổ sung và hồ sơ trùng

Một ca riêng có hai người hưởng tỷ lệ rõ A 70%, B 30%, không phát sinh phần lẻ:

- Tổng quyền lợi lần đầu được duyệt và trả thành công: 100.000 đồng.
- Chứng cứ bổ sung được xác minh làm tổng quyền lợi tăng lên 160.000 đồng.
- Giới hạn dùng chung còn đủ, không có hồ sơ khác chi hoặc giữ chỗ.
- A nộp lại chính bộ chứng cứ đã tính qua kênh thứ hai.

Tính tổng phần mới của A/B và khoản chi tăng thêm. Nêu cách xử lý lần nộp lại. Nếu chỉ A chưa có xác minh tài khoản cho đợt chi bổ sung, có được tự chuyển phần tăng của A sang B không?

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1**

A đạt phần số học vì từng phần hợp lệ và tổng bằng 100%. B thiếu 0,01 điểm phần trăm; cần làm rõ phần chia, không tự bù người thứ ba. C vượt 5 điểm phần trăm; không chuẩn hóa lại theo 60:25:20 khi chưa có chỉ định xác nhận. D chưa đủ dữ liệu về dòng trống; không coi là 0 hoặc tự chia phần còn lại. E có phần âm dù tổng là 100%; không được chấp nhận.

D thể hiện một tỷ lệ rõ xen với dữ liệu thiếu, chưa chứng minh ý định hoặc cơ chế chia. Hồ sơ không xác định thứ tự/tỷ lệ nhưng đã được xác minh đúng căn cứ chia đều là trường hợp nghiệp vụ khác. Phải lưu cơ chế và nguồn kết luận, không suy chỉ từ các ô trống.

**Bài 2**

Phần lý thuyết của mỗi người là 100.001/3 = 33.333 và 2/3 đồng. Ba phần nguyên cộng 99.999; còn 2 đồng. Theo thứ tự đã xác nhận, An nhận 33.334, Bình 33.334, Chi 33.333. Tổng bằng 100.001 đồng. Căn cứ là chia đều chính xác; việc phân hai đồng chỉ thực hiện quy tắc làm tròn, không thay đổi ý nghĩa quyền hưởng và không cần tự biến thành 33,33/33,33/33,34%.

**Bài 3**

Dùng V1 vì sự kiện 30/06 và V2 không hồi tố: Lan 1.200.000, An 800.000 đồng. Lưu bằng chứng xác minh ngày sự kiện cùng văn bản xác nhận phạm vi/ngày hiệu lực V1–V2; ngày tiếp nhận cũng cần lưu nhưng không thay cho ngày sự kiện. Nếu chưa xác minh được ngày sự kiện, chưa đủ căn cứ tự chọn tỷ lệ và chốt phần tiền; tiếp tục xác minh, không tự chọn V2 chỉ vì hồ sơ nhận tháng 7.

**Bài 4**

Lần đầu A đã nhận 70.000, B 30.000. Tổng mới A = 160.000 × 70% = 112.000; B = 48.000. Chi thêm A = 42.000, B = 18.000, tổng tăng 60.000 đồng. Lần gửi lại không tăng quyền lợi; liên kết hồ sơ gốc, kiểm chứng nội dung đã được sử dụng và không tạo quyết định/tiền mới. Thiếu xác minh tài khoản của A không cho phép đổi tỷ lệ hay chuyển 42.000 sang B. Giữ riêng phần nghĩa vụ, điều kiện thanh toán và nhánh xử lý theo quy trình có căn cứ.

</details>

## 9. Câu hỏi tự kiểm tra

1. Vì sao tổng tỷ lệ bằng 100% chưa đủ để chấp nhận một yêu cầu đổi người thụ hưởng?
2. Tại sao không cộng 100% của nhóm chính với 100% của nhóm dự phòng để báo lỗi?
3. Ba tỷ lệ 33,33% khác cơ chế chia đều chính xác ba người ở điểm nào?
4. Trong tình huống chính, tại sao phải tính giới hạn chung trước khi chia QL2 cho Lan, An và Bình?
5. Hồ sơ bổ sung, hồ sơ gửi lại và lệnh thanh toán thử lại khác nhau thế nào về tác động lên phần được hưởng?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Còn phải xác minh người có quyền yêu cầu, các đồng ý và xác nhận cần thiết, danh tính, phạm vi quyền lợi và hiệu lực. Số học đúng không làm phát sinh thẩm quyền hoặc thay thế bằng chứng.
2. Hai nhóm có thể được xét theo điều kiện khác nhau, không phải cùng chia đồng thời một khoản. Cần kiểm tổng theo đúng nhóm và hiểu điều kiện kích hoạt; không tự đặt cơ chế thay thế cho một phần khi sản phẩm chưa nói rõ.
3. Ba tỷ lệ cộng 99,99%, còn thiếu phần chia. Chia đều có phần 1/3 chính xác, chỉ phát sinh phần lẻ khi đổi thành đơn vị tiền thanh toán. Cần phân biệt dữ liệu quyền hưởng với kỹ thuật làm tròn.
4. QL1 và QL2 cùng dùng một giới hạn sự kiện 1.500.000 theo dữ kiện. Sau QL1 chỉ còn 299.993 cho QL2; đó là B2 để chia. Nếu chia 400.000 hoặc cấp mỗi người một giới hạn riêng sẽ vượt cam kết chung.
5. Bổ sung có thể làm thay đổi dữ kiện đủ căn cứ và tổng quyết định, nhưng không tự tạo thêm quyền lợi. Gửi lại cùng yêu cầu/chứng cứ không được tăng dữ kiện đã tính. Thử lại thanh toán xử lý việc thực hiện một nghĩa vụ đã có, cần kiểm tra trạng thái để không chuyển tiền hai lần.

</details>

## 10. Checklist rà soát đặc tả nhiều người thụ hưởng

- [ ] Đã tách bên mua, người được bảo hiểm, người hưởng, người nộp hồ sơ và người nhận thay.
- [ ] Tập chỉ định gắn đúng hợp đồng, người, quyền lợi và nhóm chia.
- [ ] Danh tính đã được kiểm tra; dòng trùng không bị gộp hoặc xóa âm thầm.
- [ ] Cơ chế tỷ lệ rõ, chia đều hoặc thứ tự có căn cứ được lưu riêng.
- [ ] Tỷ lệ trống, 0, âm, vượt 100% và quá độ chính xác có cách xử lý rõ.
- [ ] Tổng được kiểm bằng giá trị chính xác trong đúng nhóm, không bằng số hiển thị đã làm tròn.
- [ ] Thẩm quyền, chấp thuận, xác nhận và khoảng hiệu lực có dấu vết.
- [ ] Quyết định hồ sơ cũ có thể truy ngược đúng phiên bản liên quan đến sự kiện.
- [ ] Tổng khoản được chia đã xét đúng phạm vi, khấu trừ nếu có, giới hạn và hạn mức chung.
- [ ] Quy tắc làm tròn bảo toàn tổng, ổn định khi chạy lại và có thể giải thích.
- [ ] Tiền đã trả, phần còn phải trả và khoản điều chỉnh được theo dõi từng người/quyền lợi.
- [ ] Có kiểm thử chứng cứ bổ sung, hồ sơ trùng và thử lại thanh toán.
- [ ] Người chưa đủ điều kiện thanh toán không bị tự động chuyển phần cho người khác.
- [ ] Ngoại lệ chưa chốt có người chịu trách nhiệm và quyết định cần xác minh, không bị che bằng công thức.

## 11. Ghi nhớ

Phân chia quyền lợi là một chuỗi quyết định: đúng khoản tiền, đúng tập người, đúng căn cứ, đúng phiên bản, đúng tỷ lệ rồi mới đến đúng số đồng. Kiểm tra 100% chỉ là một mắt xích.

Đặc tả tốt phải trả lời được cả tổng tiền lẫn từng người: được hưởng bao nhiêu, đã trả bao nhiêu, còn phải trả hoặc điều chỉnh bao nhiêu, và dựa vào bằng chứng nào. Nhiều người thụ hưởng không tạo nhiều lần trách nhiệm bảo hiểm cho cùng một khoản.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây đã được mở đối chiếu ngày 17/12/2026. Tình huống, mã dữ liệu và quy tắc làm tròn trong bài do bài học tự đặt, không trích từ các nguồn này.

1. [Văn phòng Quốc hội — Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, Luật Kinh doanh bảo hiểm](https://vanban.chinhphu.vn/?docid=217203&pageid=27160), [PDF chính thức, Điều 41–42](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf): căn cứ đối chiếu về chỉ định, thay đổi, nhiều người thụ hưởng và hợp đồng nhóm.
2. [NAIC — Life Insurance](https://content.naic.org/consumer/life-insurance.htm): ví dụ cách giải thích nhiều người thụ hưởng và phần chia. Bối cảnh Hoa Kỳ, không dùng thay luật hoặc điều khoản của sản phẩm tại Việt Nam.
3. [Insurance Compact — Individual Life Insurance Application Standards, mục F: Beneficiary](https://www.insurancecompact.org/standards/record-adopted-standards/individual-life-insurance-application-standards): tham khảo cấu trúc dữ liệu nhận diện và cách diễn đạt nhóm; chỉ áp dụng trong phạm vi chuẩn của nguồn.
