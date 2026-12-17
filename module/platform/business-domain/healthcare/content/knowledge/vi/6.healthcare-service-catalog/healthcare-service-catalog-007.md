# Dịch vụ gửi ngoài và cơ sở thực hiện được chỉ định

> **Trọng tâm bài học:** Phân tích dịch vụ gửi ngoài bằng chuỗi liên kết từ dòng chỉ định, cơ sở được chọn, lần điều phối đến kết quả và chứng từ đối tác. **Nguyên tắc cốt lõi:** Giữ riêng trách nhiệm thực hiện, quyền truy cập và phần tiền từng bên chịu; mọi đổi nơi, hủy, gửi lại hoặc điều chỉnh phải để lại dấu vết, không biến thành dịch vụ mới ngoài ý muốn.

## Mục tiêu học tập

- Phân biệt cơ sở tiếp nhận, đơn vị cung ứng theo hợp đồng, địa điểm được chỉ định và địa điểm thực hiện thực tế.
- Thiết kế bộ dữ liệu danh mục gửi ngoài có ánh xạ mã, hiệu lực và ảnh chụp giao dịch đủ để truy ngược theo từng dòng.
- Kiểm chứng các luồng đặt trùng lịch, gộp hồ sơ, hủy sau thu tiền và tiếp nhận bản kết quả điều chỉnh bằng dữ kiện giả lập.
- Tính và đối chiếu riêng giá thu, phần mỗi bên chịu, tiền đã nhận, khoản phải trả đối tác và tiền hoàn.
- Xây dựng tiêu chí nghiệm thu cho quyền truy cập theo đối tượng, phản hồi đến muộn và chứng từ sai địa điểm hoặc sai giá.

Một dịch vụ xuất hiện trong danh mục của cơ sở tiếp nhận không có nghĩa cơ sở đó trực tiếp thực hiện dịch vụ. Khi một phần công việc được chuyển sang đơn vị khác, hệ thống phải trả lời riêng ba câu hỏi: **ai chịu trách nhiệm tiếp nhận người bệnh, ai được phép thực hiện dòng chỉ định này và ai thu, trả từng khoản tiền**. Gộp ba vai trò vào một trường “nhà cung cấp” sẽ gây nhầm lẫn khi đổi nơi thực hiện, nhận kết quả hoặc hoàn tiền.

Bài học tập trung vào phân tích nghiệp vụ gửi ngoài trong chuỗi đặt lịch, tiếp nhận, quản lý lượt khám, chỉ định, nhận kết quả và viện phí. Toàn bộ cơ sở, mã định danh, mức giá và chính sách dưới đây là **giả lập để thiết kế và kiểm thử hệ thống**, không đại diện cho quy định hiện hành hay hợp đồng thực tế. Các điều kiện chuyên môn cần được tổ chức có thẩm quyền cung cấp; bài học không hướng dẫn lựa chọn dịch vụ cho người bệnh, chẩn đoán, điều trị, lấy mẫu, bảo quản, vận chuyển hay xử lý vật liệu sinh học.

## 1. Hiểu đúng quan hệ giữa dịch vụ và cơ sở thực hiện

### 1.1. Các vai trò không được đồng nhất

| Vai trò | Ý nghĩa nghiệp vụ | Điều cần lưu rõ |
|---|---|---|
| Cơ sở tiếp nhận | Quản lý việc tiếp nhận và lượt khám tại chỗ | Mã cơ sở, lượt khám, đầu mối theo dõi yêu cầu gửi ngoài |
| Đơn vị cung ứng theo hợp đồng | Bên ký thỏa thuận cung ứng dịch vụ | Mã pháp nhân giả lập, hợp đồng, thời hạn và phạm vi dịch vụ |
| Cơ sở thực hiện được chỉ định | Địa điểm cụ thể được chốt cho một dòng chỉ định | Mã địa điểm, phiên bản danh mục, căn cứ lựa chọn, thời điểm chốt |
| Cơ sở thực hiện thực tế | Địa điểm được xác nhận đã thực hiện | Mã địa điểm, chứng từ xác nhận; phải được kiểm tra với nơi đã chỉ định |
| Bên thu tiền | Bên nhận thanh toán từ người bệnh hoặc bên chi trả khác | Đơn vị thu, khoản phải thu, giao dịch và chứng từ liên quan |
| Bên chịu chi phí | Người bệnh, bên bảo hiểm hoặc bên tài trợ theo phân bổ đã xác nhận | Số tiền theo từng bên, căn cứ và trạng thái xác nhận |

“Được chỉ định” trong tên bài là **được chọn và ghi nhận trong hồ sơ nghiệp vụ của yêu cầu**, không tự chứng minh một quyền lợi bảo hiểm hoặc giấy phép hoạt động. Một đơn vị cung ứng có thể có nhiều địa điểm, nhưng hợp đồng có thể chỉ cho phép một số địa điểm nhận từng dịch vụ. Không được suy ra rằng mọi chi nhánh đều dùng chung điều kiện.

Ví dụ: Cơ sở Giả lập A tiếp nhận người bệnh. Đối tác Giả lập B có địa điểm B1 và B2. Trong bộ dữ liệu học tập, dịch vụ `GN-01` chỉ được gửi tới B1. Nếu một phản hồi ghi B2, hệ thống phải chuyển sang xử lý sai lệch, không tự thay B1 bằng B2 để làm cho hai bản ghi khớp nhau.

### 1.2. Phân biệt các đối tượng trong hồ sơ

| Đối tượng | Câu hỏi mà đối tượng trả lời | Không được hiểu thành |
|---|---|---|
| Hồ sơ người bệnh | Đây là người nào trong hệ thống? | Một cuộc hẹn hoặc một lần sử dụng dịch vụ |
| Lịch hẹn | Đã giữ chỗ nào, tại đâu, vào khung nào? | Bằng chứng người bệnh đã đến hay dịch vụ đã hoàn thành |
| Lượt khám | Đợt tiếp nhận nào đang quản lý hoạt động? | Hồ sơ người bệnh tồn tại lâu dài |
| Chỉ định | Yêu cầu dịch vụ do người có thẩm quyền tạo | Kết quả hoặc một khoản đã thu |
| Dòng chỉ định | Dịch vụ cụ thể, số lượng, trạng thái và cơ sở được chọn | Toàn bộ các dịch vụ trong cùng một chỉ định |
| Yêu cầu gửi ngoài | Hồ sơ điều phối một hoặc nhiều dòng tới đúng đối tác | Lịch hẹn ngoài hoặc hóa đơn của đối tác |
| Kết quả | Nội dung phản hồi có nguồn gốc và phiên bản | Trạng thái đã thu tiền hoặc đã đối soát |

Quan hệ thường gặp là một hồ sơ người bệnh có nhiều lượt khám; một lượt khám có nhiều chỉ định; một chỉ định có nhiều dòng. Một dòng gửi ngoài có thể có nhiều lần gửi hoặc lần đặt chỗ, nhưng chỉ một phương án thực hiện đang có hiệu lực tại một thời điểm theo chính sách giả lập của bài. Dòng chỉ định nội bộ phải được giữ ổn định khi tạo lại yêu cầu gửi, để không phát sinh dịch vụ mới chỉ vì gửi thông điệp lại.

Một mô hình liên kết tối thiểu:

```mermaid
flowchart TD
    NB["Hồ sơ người bệnh"] --> LK["Lượt khám"]
    LK --> CD["Chỉ định"]
    CD --> LN["Dòng chỉ định ổn định"]
    LN --> REQ["Yêu cầu và lần điều phối"]
    REQ --> SITE["Cơ sở được chỉ định"]
    REQ --> APPT["Lịch hẹn ngoài nếu có"]
    REQ --> LOG["Nhật ký bàn giao hồ sơ"]
    REQ --> EXT["Mã tham chiếu đối tác"]
    LN --> RESULT["Kết quả và các phiên bản"]
    EXT --> RESULT
    LN --> AR["Khoản phải thu và phân bổ"]
    LN --> AP["Khoản phải trả đối tác"]
    RESULT --> CHECK["Đối chiếu chứng từ theo dòng"]
    AP --> CHECK
```

## 2. Thiết kế danh mục gửi ngoài và quy tắc chọn nơi thực hiện

### 2.1. Những nhóm dữ liệu cần có

Danh mục gửi ngoài không chỉ là một cờ `external = true`. Cần tách các lớp dữ liệu để thay đổi hợp đồng không làm biến dạng hồ sơ cũ.

| Nhóm | Thuộc tính cần phân tích | Kiểm soát tiêu biểu |
|---|---|---|
| Dịch vụ nội bộ | Mã, tên hiển thị, đơn vị tính, trạng thái hoạt động | Mã ổn định; đổi tên không tạo dịch vụ mới ngoài ý muốn |
| Ánh xạ sang đối tác | Mã dịch vụ nội bộ, đối tác, mã dịch vụ bên ngoài, phiên bản | Không ghép theo tên gần giống; thiếu ánh xạ thì chưa gửi |
| Quan hệ cung ứng | Đối tác, địa điểm thực hiện, phạm vi, ngày bắt đầu và kết thúc | Địa điểm phải thuộc phạm vi đã cấu hình |
| Điều kiện tiếp nhận | Các trường hành chính bắt buộc, kênh gửi, xác nhận cần có | Không tự bổ sung điều kiện chuyên môn chưa được phê duyệt |
| Chính sách điều phối | Cơ sở mặc định, danh sách thay thế, quyền đổi nơi | Mặc định chỉ là gợi ý; vẫn cần kiểm tra điều kiện tại giao dịch |
| Cam kết thời gian | Mốc bắt đầu tính, thời hạn phản hồi, lịch làm việc, cách xử lý tạm dừng | Không dùng một “thời gian trả kết quả” mơ hồ cho mọi mốc |
| Biểu giá và thanh toán | Giá thu, giá trả đối tác, tiền tệ, hiệu lực, mô hình thu tiền | Phân biệt giá bán với khoản phải trả |
| Quyền lợi chi trả | Bên chi trả, phạm vi dịch vụ và địa điểm, điều kiện xác nhận | Quyền lợi chưa xác nhận phải được thể hiện là dự kiến |
| Kênh kết quả | Cách nhận, mã tham chiếu, người tiếp nhận, quy tắc phiên bản | Tiếp nhận kỹ thuật không đồng nghĩa đã cho phép công bố |

Không mặc định rằng một trường “có bảo hiểm” là đủ. Trong mô hình phân tích, điều kiện chi trả có thể phụ thuộc đồng thời vào dịch vụ, nơi thực hiện, đối tượng, mốc hiệu lực và hồ sơ phê duyệt. Mỗi điều kiện phải có nguồn xác nhận riêng trong cấu hình giả lập hoặc được đánh dấu chờ làm rõ khi triển khai.

### 2.2. Cách xác định cơ sở được chỉ định

Đối với một dòng chỉ định, quy trình lựa chọn nên đi qua các điểm kiểm tra sau:

1. Xác nhận dịch vụ có phương thức gửi ngoài và còn hoạt động.
2. Tìm các quan hệ cung ứng, địa điểm và ánh xạ mã có hiệu lực tại mốc áp dụng.
3. Kiểm tra điều kiện hành chính cần có và trạng thái tiếp nhận của đối tác.
4. Kiểm tra khung hẹn hoặc năng lực tiếp nhận nếu dịch vụ yêu cầu đặt chỗ.
5. Tách thông tin quyền lợi dự kiến, phần người bệnh phải chịu và các khoản chưa xác nhận.
6. Cho người có quyền chốt phương án; ghi lại cơ sở, phiên bản giá và căn cứ lựa chọn.
7. Kiểm tra lại trước khi phát hành yêu cầu nếu dữ liệu nền đã thay đổi trong lúc người dùng thao tác.

Đầu ra có thể là “đã chốt B1”, “chờ xác nhận quyền lợi” hoặc “không có cơ sở phù hợp”. Không nên tự động chọn một cơ sở ngoài danh sách được phép chỉ vì giá thấp hơn hoặc có chỗ sớm hơn. Các quyết định về tính phù hợp chuyên môn nằm ngoài thuật toán hành chính của bài học.

### 2.3. Hiệu lực và ảnh chụp giao dịch

BA cần xác định **mốc nào quyết định điều gì**. Ngày tạo chỉ định, ngày chốt giá, ngày gửi và ngày thực hiện có thể khác nhau. Hệ thống không nên dùng tùy ý một ngày cho tất cả các điều kiện.

Trong ví dụ của bài:

- Giá thu được chốt khi người có quyền xác nhận báo giá.
- Khả năng gửi tới địa điểm được kiểm tra khi chốt nơi và trước khi phát hành yêu cầu.
- Khoản phải trả đối tác được xác định theo phiên bản hợp đồng và mốc đã quy ước trong hợp đồng giả lập.
- Thay đổi danh mục chỉ áp dụng về sau, không tự ghi lại giá hoặc địa điểm trong giao dịch đã phát hành.

“Ảnh chụp giao dịch” là bộ giá trị được giữ cùng dòng chỉ định: tên dịch vụ tại thời điểm đó, địa điểm, mã đối tác, phiên bản ánh xạ, giá, bên thu và chính sách đã áp dụng. Vẫn giữ liên kết tới danh mục gốc để tra cứu, nhưng không phụ thuộc hoàn toàn vào giá trị hiện tại của danh mục khi xem lịch sử.

Nếu quan hệ cung ứng hết hiệu lực sau khi đã nhận yêu cầu, cần một quyết định nghiệp vụ rõ ràng: tiếp tục phần đã được nhận theo thỏa thuận, hay dừng và điều phối lại. Đây là tình huống cần phê duyệt theo chính sách, không được tự hợp thức hóa bằng cách sửa ngày trên hợp đồng.

## 3. Luồng nghiệp vụ và nhật ký bàn giao hành chính

### 3.1. Luồng chính

| Bước | Nội dung cần quản lý | Điều kiện chuyển bước |
|---|---|---|
| Chuẩn bị | Liên kết đúng người bệnh, lượt khám, dòng chỉ định; kiểm tra trường bắt buộc | Chỉ định hợp lệ; người thao tác có quyền; chưa có yêu cầu đang hiệu lực gây trùng |
| Chốt phương án | Chọn cơ sở, kênh gửi, báo giá và phân bổ dự kiến | Có phiên bản danh mục và nguồn xác nhận cần thiết |
| Phát hành | Tạo mã yêu cầu và gửi hồ sơ tối thiểu | Có khóa chống gửi trùng; lưu vết dữ liệu đã gửi |
| Xác nhận tiếp nhận | Nhận chấp nhận hoặc từ chối kèm mã tham chiếu đối tác | Kiểm tra đúng đối tác, yêu cầu và từng dòng |
| Điều phối lịch | Giữ, xác nhận hoặc đổi khung hẹn bên ngoài nếu có | Không biến lịch hẹn nội bộ thành lịch hẹn ngoài một cách ngầm định |
| Theo dõi | Ghi nhận tiến độ hành chính và thời hạn phản hồi | Có nguồn và thời điểm cập nhật; không suy đoán đã thực hiện từ việc đã gửi |
| Nhận kết quả | Lưu bản nhận, kiểm tra định danh, trạng thái và phiên bản | Đối chiếu được dòng chỉ định và cơ sở thực hiện |
| Tiếp nhận/công bố | Người có quyền xác nhận tính đầy đủ hành chính, cho phép luồng công bố theo chính sách | Không thay thế bước thẩm định chuyên môn nếu hệ thống yêu cầu |
| Đóng điều phối | Xử lý xong dòng, ngoại lệ và tài liệu liên quan | Không nhất thiết đồng thời đóng công nợ |

Nếu đối tác chỉ chấp nhận một phần yêu cầu, phải xử lý ở cấp dòng. Không được đánh dấu toàn bộ chỉ định là “đã nhận” khi chỉ một trong ba dòng có xác nhận.

### 3.2. Tách các trục trạng thái

Một trường trạng thái chung như “hoàn thành” không đủ cho gửi ngoài. Có thể đã nhận kết quả nhưng đối tác chưa xuất chứng từ; cũng có thể đã thu đủ nhưng yêu cầu bị từ chối.

| Trục | Trạng thái minh họa | Điều không được suy ra |
|---|---|---|
| Điều phối | Nháp, đã phát hành, được chấp nhận, bị từ chối, yêu cầu hủy, đã hủy, đóng | “Đã phát hành” không phải “được chấp nhận” |
| Lịch hẹn | Chưa đặt, giữ chỗ, đã xác nhận, đổi hẹn, đã hủy | Có lịch không có nghĩa đã sử dụng dịch vụ |
| Kết quả | Chưa nhận, đã nhận chờ kiểm tra, được tiếp nhận, đã công bố, có bản điều chỉnh | Nhận tệp không có nghĩa bản đó đã được công bố |
| Tài chính | Chưa thu, thu một phần, thu đủ, chờ hoàn, hoàn một phần, hoàn xong | Thu đủ không cho phép xóa lịch sử khi hủy |
| Đối soát đối tác | Chưa ghi nhận, chờ đối soát, có chênh lệch, đã xác nhận, đã thanh toán | Xác nhận kết quả không có nghĩa phải trả bất kỳ khoản nào đối tác khai báo |

Trên mỗi trục cần định nghĩa sự kiện, vai trò, điều kiện chuyển và cách xử lý lặp. “Yêu cầu hủy” là trạng thái chờ trả lời, chưa phải “đã hủy”. Một bản kết quả điều chỉnh không đưa khoản thu về “chưa thu” và không tự tạo thêm dịch vụ.

### 3.3. Nhật ký bàn giao: theo dõi quyền quản lý hồ sơ, không mô tả thao tác chuyên môn

Ở đây, bàn giao chỉ là **bàn giao quyền xử lý hồ sơ và chứng từ hành chính**. Bài học không quy định cách bàn giao mẫu hay vật liệu. Mỗi lần chuyển hồ sơ cần đủ thông tin để biết bên nào đang chịu trách nhiệm phản hồi:

- Mã sự kiện, mã yêu cầu, mã dòng chỉ định và mã tham chiếu đối tác.
- Bên gửi, bên nhận, địa điểm được chỉ định và đầu mối chịu trách nhiệm.
- Thời điểm phát sinh, thời điểm hệ thống nhận và múi giờ dùng để đối chiếu.
- Danh sách tài liệu hoặc phiên bản tài liệu đã gửi; chỉ lưu dữ liệu cần thiết.
- Trạng thái bàn giao: đã gửi, đã nhận, từ chối hoặc chờ xác minh.
- Người hoặc tài khoản hệ thống thực hiện, căn cứ cấp quyền và mã tương quan giao dịch.
- Sai lệch, lý do từ chối, người xử lý và sự kiện khắc phục tiếp theo.

Không sửa sự kiện “đã gửi B1” thành “đã gửi B2” khi điều phối lại. Giữ sự kiện cũ, kết thúc lần điều phối cũ theo đúng kết quả, rồi tạo lần mới. Trường “người đang phụ trách” có thể cập nhật, nhưng lịch sử chuyển trách nhiệm không được mất.

### 3.4. Chống gửi trùng và phản hồi đến sai thứ tự

Đường truyền hết thời gian chờ không chứng minh đối tác chưa nhận. Cần tra cứu theo mã yêu cầu trước khi tạo mới; nếu gửi lại thì dùng cùng khóa chống trùng cho cùng nội dung nghiệp vụ. Ví dụ khóa giả lập là `REQ-301:LN-01:ATTEMPT-01:SUBMIT`. Một thông điệp gửi lại với cùng khóa không được tạo thêm lịch hẹn, khoản phải trả hay dòng dịch vụ.

Ngược lại, lần điều phối mới sang B2 sau phê duyệt phải có mã lần mới, không tái sử dụng khóa của lần B1. Cả hai lần vẫn trỏ về cùng dòng chỉ định gốc.

Khi phản hồi đến muộn:

- Lưu lại sự kiện với thời điểm gốc và thời điểm nhận.
- Kiểm tra trạng thái hiện tại trước khi áp dụng; không cho một xác nhận cũ mở lại yêu cầu đã hủy.
- Nếu kết quả đến sau xác nhận hủy, đưa vào hàng chờ sai lệch; không tự công bố hay ghi nhận khoản phải trả mới.
- Nếu nhận phản hồi từ một địa điểm khác nơi được chỉ định, giữ nguyên dữ liệu gốc và yêu cầu xác minh, thay vì sửa địa điểm cho khớp.

## 4. Viện phí, quyền lợi và công nợ với đối tác

### 4.1. Hai mô hình thu tiền cần tách

**Mô hình A: cơ sở tiếp nhận thu và thanh toán cho đối tác.** Cơ sở A ghi khoản phải thu theo báo giá của mình, phân bổ phần các bên chịu và có một khoản phải trả riêng cho B1 theo hợp đồng. Tiền người bệnh trả không nhất thiết bằng giá B1 tính cho A.

**Mô hình B: đối tác thu trực tiếp.** Cơ sở A quản lý điều phối nhưng không được tự ghi doanh thu hoặc khoản thu của B1 như giao dịch tiền của mình. Có thể lưu thông tin báo giá và trạng thái thanh toán do B1 xác nhận. Nếu A có khoản phí hành chính riêng được phê duyệt trong chính sách giả lập, khoản đó phải có dòng và bên thu riêng, không gộp kín vào tiền của B1.

Một yêu cầu phải xác định mô hình thu trước khi phát hành. Nếu thay mô hình sau khi đã thu, cần luồng điều chỉnh và đối chiếu, tránh để người bệnh trả hai lần cho cùng một phần dịch vụ.

### 4.2. Phân bổ rõ từng bên chịu

Trong mô hình A, với một dòng dịch vụ không có điều chỉnh khác:

```text
Giá thu được chốt
  = Phần người bệnh chịu
  + Phần bên bảo hiểm chịu đã xác nhận
  + Phần tổ chức tài trợ chịu đã xác nhận
  + Phần cơ sở chủ động hỗ trợ đã được phê duyệt
```

Những khoản mới dự kiến cần được gắn nhãn và tách khỏi khoản đã xác nhận. Nếu một bên chưa chấp thuận, số tiền chưa được xác nhận phải có trạng thái và người theo dõi; không âm thầm chuyển thành nợ của người bệnh. Mỗi thay đổi phân bổ phải ghi nguồn quyết định, thời điểm và thông báo cần thực hiện theo chính sách của cơ sở.

Không được nhầm các đại lượng sau:

- **Giá thu:** số tiền theo báo giá áp dụng cho giao dịch.
- **Số tiền từng bên chịu:** phân bổ của giá thu.
- **Số tiền đã nhận:** giao dịch thanh toán đã có xác nhận, theo từng người trả.
- **Số tiền phải trả đối tác:** nghĩa vụ riêng theo thỏa thuận cung ứng.
- **Số tiền hoàn:** giao dịch trả lại cho bên đã thanh toán theo hồ sơ điều chỉnh.

Phê duyệt hoàn tiền khác với đã hoàn tiền. Cần theo dõi mã giao dịch hoàn thành công và xử lý trường hợp hoàn thất bại, đồng thời tránh gửi lại lệnh hoàn khi một phản hồi bị trễ.

### 4.3. Ví dụ số liệu đã đối chiếu

Dịch vụ `GN-01`, dòng `LN-01`, giá thu chốt là **850.000 VND**. Cơ sở A thu theo mô hình A. Chính sách giả lập đã xác nhận:

| Bên chịu | Số tiền |
|---|---:|
| Người bệnh | 250.000 VND |
| Bên bảo hiểm giả lập Q | 500.000 VND |
| Phần hỗ trợ của cơ sở A | 100.000 VND |
| **Tổng phân bổ** | **850.000 VND** |

Khoản phải trả B1 theo thỏa thuận là **600.000 VND** nếu dịch vụ được ghi nhận hoàn thành theo điều kiện hợp đồng. Phần hỗ trợ 100.000 VND là phần A chịu, không phải tiền thu được. Vì vậy, không kết luận chênh lệch tiền thu với đối tác là 250.000 VND: tổng dự kiến nhận từ người bệnh và Q chỉ là 750.000 VND, còn chi phí khác và điều kiện ghi nhận chưa được xét. Bài này không suy ra lợi nhuận kế toán từ các số trên.

Tại thời điểm người bệnh vừa trả 250.000 VND nhưng Q chưa trả, trạng thái là:

- Phần người bệnh: đã thu đủ 250.000 VND.
- Phần Q: đã xác nhận chi trả nhưng còn phải thu 500.000 VND.
- Hỗ trợ của A: đã được phê duyệt 100.000 VND, không tạo yêu cầu thu người bệnh.
- Phải trả B1: theo điều kiện ghi nhận của hợp đồng, không phát sinh chỉ vì đã nhận tiền người bệnh.

Nếu toàn bộ dịch vụ bị hủy trước khi B1 xác nhận thực hiện, giả định hợp đồng học tập quy định **không phí hủy** và Q chưa thanh toán: giữ giao dịch thu gốc 250.000 VND, lập hồ sơ hoàn 250.000 VND cho người trả ban đầu, điều chỉnh phần phải thu Q từ 500.000 VND về 0, đảo phần hỗ trợ 100.000 VND về 0. Không còn khoản phải trả B1 của dòng này. Sau khi hoàn thành công, tiền thu ròng của người bệnh là 0. Đây là nhánh hủy thay thế cho nhánh hoàn thành, không cộng hai nhánh vào cùng nghĩa vụ thanh toán.

Nếu hợp đồng thực tế có phí hủy, cần một quy tắc riêng được phê duyệt về thời điểm phát sinh, số tiền, bên chịu và cách thông báo. Không sao chép giả định “không phí hủy” thành quy tắc mặc định của mọi dịch vụ.

### 4.4. Đối soát phải tới cấp dòng

Để đối chiếu chứng từ đối tác, tối thiểu cần ghép được: mã yêu cầu nội bộ, dòng chỉ định, lần điều phối đang có hiệu lực, mã thực hiện của đối tác, địa điểm thực tế, trạng thái dịch vụ, giá hợp đồng và điều chỉnh đã được duyệt. Một bảng tổng hợp theo tháng không đủ để tìm khoản trùng hoặc dịch vụ đã hủy.

Ví dụ B1 gửi chứng từ 600.000 VND hai lần cho `LN-01`: hệ thống phải nhận diện chứng từ đã ghi nhận hoặc đưa vào ngoại lệ trùng. Không được tạo thêm nghĩa vụ 600.000 VND chỉ vì tệp có tên khác. Nếu B1 tính 620.000 VND trong khi ảnh chụp giá là 600.000 VND, ghi chênh lệch 20.000 VND và chuyển đối soát, không tự sửa giá lịch sử hay tăng phần người bệnh chịu.

## 5. Quyền truy cập và thay đổi có kiểm soát

### 5.1. Ma trận quyền theo nhu cầu công việc

| Vai trò giả lập | Được xem/làm | Giới hạn cần kiểm thử |
|---|---|---|
| Tiếp nhận tại A | Định danh tối thiểu, lịch và trạng thái điều phối liên quan | Không xem toàn bộ hồ sơ chỉ vì cùng người bệnh |
| Điều phối gửi ngoài | Chọn nơi trong danh sách, gửi hồ sơ được phép, theo dõi và yêu cầu hủy | Không tự thay nội dung kết quả hoặc bỏ qua phê duyệt đổi cơ sở |
| Người phê duyệt chỉ định | Xử lý yêu cầu trong phạm vi thẩm quyền đã cấu hình | Việc sửa chỉ định phải có sự kiện và lý do riêng |
| Nhân sự nhận kết quả | Kiểm tra mã tham chiếu, nguồn, sự đầy đủ và phiên bản | Không tự chỉnh giá hoặc xác nhận nội dung chuyên môn ngoài thẩm quyền |
| Thu ngân | Khoản phải thu, giao dịch thanh toán, hồ sơ hoàn đã được duyệt | Không cần được xem toàn bộ nội dung kết quả |
| Đối soát | Giá hợp đồng, chứng từ, trạng thái thực hiện đủ để xác minh công nợ | Không được mở quyền xem hồ sơ không liên quan |
| Tài khoản đối tác B1 | Yêu cầu được phân cho B1 và phản hồi của chính B1 | Không xem B2, đối tác khác hay mọi lượt khám của một người bệnh |
| Quản trị danh mục | Cấu hình có phiên bản và hiệu lực theo quyền | Không có quyền mặc nhiên xóa lịch sử giao dịch |

Quyền cần được kiểm tra ở mức **đối tượng và hành động**, không chỉ ở màn hình. Một tài khoản không được tải kết quả bằng đường dẫn trực tiếp nếu không có quyền với yêu cầu đó. Khi đổi người phụ trách hoặc đối tác, cập nhật quyền truy cập hiện hành và giữ dấu vết truy cập cũ. Thời hạn chia sẻ, tải tài liệu và lưu giữ phải được cơ sở xác nhận trong chính sách áp dụng, không suy ra từ ví dụ học tập.

### 5.2. Đổi cơ sở được chỉ định

Khi B1 không tiếp nhận, hệ thống có thể đề xuất B2 **chỉ nếu B2 là phương án đã được phép trong bộ cấu hình liên quan**. Trước khi đổi cần kiểm tra:

1. Yêu cầu B1 đã bị từ chối hoặc việc dừng lần cũ đã được xác nhận hay chưa.
2. Có lịch, khoản thu, cam kết chi trả hay nghĩa vụ đối tác nào phải điều chỉnh không.
3. B2 có ánh xạ mã, hiệu lực, điều kiện tiếp nhận và quyền truy cập phù hợp không.
4. Giá, phần các bên chịu và thời hạn mới có cần xác nhận lại không.
5. Ai phê duyệt đổi, ai thông báo và khi nào phát hành lần điều phối mới.

Không phát hành đồng thời cho B1 và B2 nếu chính sách chỉ cho một nơi thực hiện. Trong lúc chưa xác nhận dừng B1, phải hiển thị “chờ xử lý lần cũ”, không coi đây là một yêu cầu mới độc lập không có ràng buộc.

### 5.3. Kết quả có nguồn và phiên bản

Khi nhận một kết quả từ B1, cần đối chiếu mã yêu cầu, dòng chỉ định, mã đối tác và định danh liên quan. Tên người bệnh hoặc số điện thoại giống nhau không đủ để gắn kết quả. Tệp chưa ghép được phải vào khu vực chờ xác minh với quyền truy cập hạn chế, không tự hiện trên hồ sơ có tên gần nhất.

Khi B1 phát hành bản điều chỉnh:

- Lưu bản mới với mã phiên bản và quan hệ “thay thế bản nào”.
- Giữ nguyên bản trước, nguồn phát hành, thời điểm nhận và các lần đã công bố.
- Ghi lý do điều chỉnh, người xác nhận tiếp nhận, thời điểm có hiệu lực trong hệ thống.
- Đánh dấu bản đang được dùng để tránh hiển thị hai bản như hai dịch vụ khác nhau.
- Tạo việc thông báo tới các bên đã được cấp quyền nhận theo chính sách; theo dõi hoàn tất thông báo.
- Không diễn giải việc bản mới xuất hiện thành lý do tự thu thêm tiền.

BA chỉ mô tả quy trình tiếp nhận và lưu vết. Không thiết kế cơ chế để điều phối viên sửa trực tiếp nội dung chuyên môn của bản đối tác đã phát hành.

## 6. Sản phẩm mẫu: bộ hồ sơ điều phối đầu-cuối

### 6.1. Bối cảnh và dữ kiện đầu vào

Nhóm vận hành cơ sở Giả lập A cần nghiệm thu một dòng dịch vụ gửi tới B1 theo mô hình A thu. Sản phẩm mẫu dưới đây là bộ quy tắc và bằng chứng hành chính cho một luồng hoàn thành, không chứa nội dung kết quả chuyên môn. Quyền lợi Q đã được xác nhận; giả định không có thuế, phụ phí hoặc điều chỉnh khác trong bộ số liệu này.

Các mã sau chỉ dùng trong bài, không phải dữ liệu người bệnh thật:

| Đối tượng | Giá trị |
|---|---|
| Hồ sơ chính | `NB-001`, tên hiển thị “Người học thử 01” |
| Hồ sơ có thể trùng | `NB-099`, chưa được kết luận trùng chỉ bằng tên |
| Lượt khám | `LK-301`, ban đầu liên kết `NB-001` |
| Chỉ định và dòng | `CD-301`, dòng `LN-01` cho `GN-01`, số lượng 1 |
| Yêu cầu gửi ngoài | `REQ-301`, lần `ATTEMPT-01` tới B1 |
| Mã phía đối tác | `B1-EXT-901` sau khi B1 chấp nhận |
| Mô hình thu | A thu và đối soát với B1 |
| Giá và phân bổ | 850.000 VND = người bệnh 250.000 + Q 500.000 + A hỗ trợ 100.000 |
| Giá trả B1 | 600.000 VND nếu nhánh hoàn thành đủ điều kiện |
| Lịch ngoài | `HEN-B1-301`, khung giả lập `SLOT-21` |

Các bài thực hành dùng bộ dữ kiện này như những nhánh kiểm thử độc lập. Không cộng tiền, sự kiện hủy hoặc phiên bản kết quả giữa các nhánh hoặc với luồng hoàn thành trong sản phẩm mẫu.

### 6.2. Sản phẩm đầu ra của nhánh hoàn thành

Ảnh chụp giao dịch giả lập `SNAP-301` gắn với `LN-01` lưu: dịch vụ `GN-01`, địa điểm B1, ánh xạ `MAP-01-v1`, hợp đồng `HD-01-v1`, giá thu 850.000 VND, giá trả B1 600.000 VND, mô hình A thu và phân bổ 250.000/500.000/100.000 VND. Trong bộ dữ kiện này, B1 là địa điểm duy nhất được phép; quy tắc hiệu lực đã được người có quyền kiểm tra khi chốt và trước phát hành.

| Mốc | Sự kiện và bằng chứng cần lưu | Trạng thái hoặc đầu ra sau mốc |
|---|---|---|
| M1 | Người có quyền chốt `LN-01`, `SNAP-301` và nguồn xác nhận Q | Liên kết `NB-001 → LK-301 → CD-301 → LN-01`; phân bổ đủ 850.000 VND; chưa coi là tiền đã nhận |
| M2 | Điều phối phát hành `REQ-301/ATTEMPT-01` tới B1 với khóa chống trùng; lưu danh sách tài liệu được phép chia sẻ | Đã phát hành, chờ B1; không tạo thêm dòng chỉ định hoặc khoản phải trả chỉ vì gửi thành công |
| M3 | B1 xác nhận bằng `B1-EXT-901`; lịch `HEN-B1-301` tại `SLOT-21` được xác nhận; thu thành công `PAY-301` | Một lịch hiệu lực; tiền người bệnh đã nhận 250.000 VND; Q còn phải thu 500.000 VND; hỗ trợ A 100.000 VND không phải khoản thu |
| M4 | B1 gửi bằng chứng hoàn thành hành chính đúng dòng và bản `KQ-901-v1`; nhân sự có quyền đối chiếu định danh, nguồn và phiên bản | Đã nhận chờ kiểm tra, chưa tự công bố; bản nhận gốc được giữ nguyên, không cần đọc nội dung chuyên môn trong bài học |
| M5 | Người có quyền hoàn tất bước tiếp nhận và cho phép công bố theo cấu hình; B1 gửi chứng từ `BILL-B1-301`; người đối soát xác nhận đã đủ điều kiện hợp đồng | Kết quả được công bố cho đúng đối tượng; chứng từ được ghép đúng `LN-01`, B1 và `HD-01-v1`; xác nhận nghĩa vụ trả B1 600.000 VND, chưa coi là đã thanh toán |
| M6 | Q trả thành công `PAY-Q-301` 500.000 VND; A trả B1 thành công `PAY-B1-301` 600.000 VND theo phê duyệt | Tiền thực nhận tổng cộng 750.000 VND; phần hỗ trợ vẫn là 100.000 VND; phải thu Q và phải trả B1 còn 0; đóng điều phối khi không còn ngoại lệ |

Mỗi sự kiện có mã riêng, tài khoản thực hiện, thời điểm phát sinh/tiếp nhận, mã đối tượng, nguồn chứng từ và kết quả xử lý. Bộ đầu ra cuối cùng cho phép đi từ `BILL-B1-301` ngược về B1, `ATTEMPT-01`, `REQ-301`, `LN-01` và `LK-301`. Không lấy 850.000 trừ 600.000 để kết luận lợi nhuận: 100.000 là phần A hỗ trợ, không phải tiền đã thu, và bộ mẫu chưa xét các chi phí khác.

### 6.3. Tiêu chí chấp nhận có thể kiểm chứng

| Mã | Given — dữ kiện có trước | When — sự kiện | Then — kết quả quan sát được |
|---|---|---|---|
| AC-01 | `SNAP-301` chỉ cho B1, ánh xạ và hợp đồng còn hiệu lực tại mốc áp dụng | Phát hành tới B1 | Yêu cầu giữ ảnh chụp đúng phiên bản; nếu thiếu ánh xạ thì dừng phát hành và nêu trường thiếu |
| AC-02 | `ATTEMPT-01` đã được B1 nhận, lịch `HEN-B1-301` đã xác nhận | Gửi lại cùng khóa và cùng nội dung | Trả lại tham chiếu cũ; vẫn một yêu cầu có hiệu lực, một lịch; không phát sinh khoản tiền mới |
| AC-03 | B1 chỉ được giao `REQ-301` và bộ tài liệu tối thiểu | B1 mở một lượt khám khác của `NB-001` | Từ chối truy cập và ghi nhận sự kiện; việc cùng người bệnh không cấp thêm quyền |
| AC-04 | Đã nhận `KQ-901-v1`, chưa hoàn tất kiểm tra | Điều phối viên yêu cầu công bố ngoài thẩm quyền | Không công bố; tạo việc chờ người có quyền, không tự sửa nội dung bản nhận |
| AC-05 | Chứng từ B1 600.000 VND đã ghi nhận | Nhận bản sao cùng nghĩa vụ với tên tệp khác | Không tạo công nợ thứ hai; lưu lần nhận để truy vết và đối chiếu mã chứng từ/nguồn |
| AC-06 | B1 xác nhận hủy không phí trước thực hiện; đã thu người bệnh 250.000 VND, Q chưa trả | Hoàn tiền thất bại | Dịch vụ đã hủy nhưng tiền còn chờ hoàn; giữ giao dịch thu gốc, Q và hỗ trợ A điều chỉnh về 0; không báo “đã hoàn” |

### 6.4. Vì sao chọn thiết kế này và xử lý nhánh biên

1. **Giữ dòng chỉ định ổn định, tách lần điều phối:** Mọi lần gửi lại hay đổi nơi đều truy ngược về cùng dịch vụ; giảm nguy cơ tính tiền hai lần và vẫn giải thích được lịch sử B1/B2.
2. **Tách giá, phân bổ và luồng tiền:** Có thể đối chiếu 850.000 VND phần chịu với 750.000 VND tiền thực nhận mà không biến 100.000 VND hỗ trợ thành tiền thu. Khoản 600.000 VND trả B1 có điều kiện và chứng từ riêng.
3. **Tách quyền tiếp nhận, công bố và thanh toán:** Nhận được tệp chưa đủ để công bố; kết quả đúng mã cũng chưa đủ để thanh toán một chứng từ sai giá. Mỗi việc có người chịu trách nhiệm riêng.
4. **Giữ ảnh chụp và sự kiện thay vì sửa lịch sử:** Có thể giải thích giá cũ khi danh mục đổi, truy nguồn kết quả đã công bố và phát hiện thông điệp lặp hoặc đến muộn.

**Nhánh ngoại lệ thay thế, không nối vào M6:** Nếu tại M3 người bệnh yêu cầu hủy, A chỉ ghi “yêu cầu hủy” cho tới khi B1 xác nhận. Với giả định hủy không phí trước thực hiện và Q chưa trả, hồ sơ điều chỉnh `ADJ-301` giảm phải thu Q từ 500.000 về 0, hỗ trợ A từ 100.000 về 0 và không còn nghĩa vụ trả B1. Hồ sơ hoàn `REF-301` tham chiếu `PAY-301` trả 250.000 VND cho người trả ban đầu. Chỉ sau xác nhận hoàn thành công mới ghi tiền thu ròng của người bệnh bằng 0; phản hồi chấp nhận cũ không được mở lại yêu cầu đã hủy. Nếu chưa có xác nhận hủy hoặc có tranh chấp phí, giữ việc chờ xác minh, không áp dụng kết luận tiền của nhánh không phí.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chọn “Đối tác B” rồi mặc định mọi chi nhánh đều được nhận | Gộp đơn vị hợp đồng với địa điểm; B2 có thể nằm ngoài phạm vi của `GN-01` | Lưu riêng đối tác, B1, phiên bản quan hệ cung ứng; B2 ngoài danh sách thì chặn phát hành, không sửa B1 thành B2 cho khớp |
| Mở giao dịch cũ và hiển thị toàn bộ giá theo danh mục hiện tại | Không giữ ảnh chụp; số tiền lịch sử thay đổi dù chưa có quyết định điều chỉnh | Dùng `SNAP-301` cho dòng đã phát hành; thay giá phải có bản điều chỉnh, căn cứ và người phê duyệt |
| Đánh “hoàn thành” ngay khi gửi yêu cầu hoặc nhận tệp | Một trạng thái che lấp các trục; công bố hoặc trả tiền khi chưa đủ bằng chứng | Tách điều phối, lịch, kết quả và tài chính; “đã phát hành → chờ tiếp nhận”, “đã nhận tệp → chờ kiểm tra” |
| Sau hết thời gian chờ, tạo yêu cầu và lịch mới | Coi lỗi phản hồi là thất bại nghiệp vụ; nhân đôi dịch vụ hoặc nghĩa vụ | Tra cứu mã yêu cầu, dùng cùng khóa cho cùng ý định; đổi nội dung cùng khóa phải báo xung đột, không trả nhầm phản hồi cũ |
| Gộp hồ sơ rồi cấp B1 quyền xem toàn bộ lịch sử người bệnh | Đồng nhất nhận diện với cấp quyền; làm lộ dữ liệu không liên quan | Giữ quan hệ mã cũ–mã chính và kiểm tra quyền theo yêu cầu/dòng; chỉ cho B1 thấy phần được giao sau gộp |
| Xóa thu gốc khi hủy hoặc coi phê duyệt hoàn là hoàn xong | Mất đối chiếu tiền; người trả chưa nhận tiền nhưng hệ thống đã đóng | Giữ `PAY-301`, tạo `REF-301` liên kết giao dịch gốc; chỉ chuyển “hoàn xong” sau xác nhận thành công, hoàn lỗi có người theo dõi |
| Ghi đè `v1` bằng `v2` và tạo thêm một dòng thu | Nhầm bản điều chỉnh với dịch vụ mới; mất nội dung đã công bố và dễ thu trùng | Lưu hai bản, liên kết thay thế, xác định bản hiện hành theo quyền và theo dõi thông báo; giữ một `LN-01`, không tự thu thêm |

## Bài thực hành

Dùng dữ kiện chung ở mục 6.1, trừ chỗ đề bài nêu rõ nhánh riêng. Năm bài tăng dần từ xử lý thao tác lặp đến phối hợp nhiều ngoại lệ; mỗi bài độc lập, không cộng dồn tiền hay sự kiện giữa các bài. Đầu ra là bảng quy tắc và bằng chứng kiểm thử hành chính, không cần nội dung kết quả chuyên môn.

### Bài 1: thao tác đặt trùng lịch ngoài

**Đề bài.** Điều phối viên xác nhận `HEN-B1-301` cho `LN-01`. Sau khi trình duyệt hết thời gian chờ, người đó nhấn lại. Hai yêu cầu mang cùng khóa chống trùng, cùng dòng, cùng lần điều phối và cùng khung `SLOT-21`. Sau đó một nhân viên khác thử đặt khung `SLOT-22` cho cùng dòng đang có lịch hiệu lực.

**Người học xác định:** phản hồi nào trả cho thao tác lặp; số lịch hiệu lực; cách xử lý yêu cầu khung khác; ảnh hưởng lên khoản thu và công nợ.

**Đầu ra cần nộp:** Bảng ba thao tác với mã lịch được trả lại, số lịch hiệu lực và quyết định về khoản thu/công nợ; nêu điều kiện để chuyển sang đổi hẹn.

### Bài 2: gộp hai hồ sơ người bệnh có kiểm soát

**Đề bài.** Sau xác minh bởi người có quyền, `NB-099` được xác nhận là hồ sơ trùng của `NB-001`. Một bản ghi điều phối cũ đang liên kết `NB-099`; `REQ-301` vẫn dùng `NB-001`. B1 gửi lại phản hồi có mã hồ sơ cũ `NB-099` nhưng mã yêu cầu và mã dòng đúng.

**Người học xác định:** mã hồ sơ chính sau gộp; các mã nào phải giữ; cách ghép phản hồi; nguy cơ lộ hồ sơ hoặc tạo dịch vụ trùng.

**Đầu ra cần nộp:** Bảng liên kết trước/sau gộp gồm mã chính, mã cũ, mã yêu cầu và dòng; thêm hai tiêu chí kiểm thử ghép phản hồi và giới hạn quyền B1.

### Bài 3: hủy dịch vụ đã thu tiền

**Đề bài.** Người bệnh đã trả 250.000 VND; Q chưa trả. B1 đã chấp nhận yêu cầu nhưng chưa xác nhận thực hiện. A gửi đề nghị hủy. Theo giả định riêng của ca, B1 xác nhận hủy không phí. Trong lúc chờ, hệ thống nhận một bản sao của xác nhận tiếp nhận cũ.

**Người học xác định:** trạng thái trước và sau xác nhận hủy; số tiền hoàn; phần của Q và A; tác động của thông điệp đến muộn.

**Đầu ra cần nộp:** Bảng trạng thái theo sự kiện, bảng điều chỉnh bốn phần tiền (người bệnh, Q, hỗ trợ A, phải trả B1) và điều kiện xác nhận hoàn thành hoàn tiền.

### Bài 4: kết quả điều chỉnh có lưu vết

**Đề bài.** `REQ-301` thuộc nhánh đã hoàn thành. B1 gửi bản `KQ-901-v1`; bản này đã được tiếp nhận và công bố cho bên có quyền. Sau đó B1 gửi `KQ-901-v2`, xác định rõ thay thế `v1` và có lý do điều chỉnh. Thông điệp gửi `v2` bị lặp hai lần.

**Người học xác định:** số phiên bản được lưu; bản hiện hành; thao tác cần thông báo; ảnh hưởng tài chính.

**Đầu ra cần nộp:** Danh sách phiên bản, bản hiện hành sau phê duyệt, công việc thông báo cần theo dõi và một tiêu chí chống tạo dịch vụ hoặc khoản thu trùng.

### Bài 5: địa điểm thực tế không khớp và chênh giá

**Đề bài.** Danh mục của ca này chỉ cho `GN-01` thực hiện tại B1. Bản xác nhận thực hiện lại ghi B2, còn chứng từ yêu cầu A trả 620.000 VND. Ảnh chụp hợp đồng của `LN-01` ghi B1 và 600.000 VND.

**Đầu ra cần nộp:** Hai phiếu ngoại lệ với bằng chứng đầu vào, người chịu trách nhiệm, điều kiện đóng và quyết định tạm thời về khoản phải trả/người bệnh.

## Câu hỏi tự kiểm tra

1. Vì sao “đối tác ký hợp đồng” và “cơ sở được chỉ định” phải là hai khái niệm khác nhau?
2. Vì sao chỉ có hồ sơ người bệnh và lịch hẹn chưa đủ để ghép một kết quả gửi ngoài vào đúng dịch vụ?
3. Khi danh mục hiện tại đã bỏ B1, có được sửa địa điểm trong một giao dịch đã phát hành để khớp danh mục mới không? Cần chốt điều gì thay vì sửa lịch sử?
4. Nếu Q mới hứa xem xét 500.000 VND mà chưa xác nhận, có thể ghi ngay đó là khoản đã thu hoặc tự chuyển toàn bộ sang người bệnh không? Vì sao?
5. Trong mô hình B thu trực tiếp, thông báo “đã thanh toán cho B1” có được dùng để tạo giao dịch tiền vào A hoặc lệnh hoàn từ A không?
6. Nhật ký tiếp nhận kết quả và nhật ký thanh toán phải tách như thế nào để một bản kết quả đúng mã không tự hợp thức hóa chứng từ sai giá?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–5</summary>

**Bài 1.** Hai lần gửi cùng ý định chỉ tạo một lịch hiệu lực và trả lại cùng tham chiếu đã có. Không tạo thêm dòng chỉ định hay khoản phải trả. Yêu cầu khung khác không được tự tạo lịch thứ hai; hệ thống phải chuyển vào luồng đổi hẹn, xác định cách giải phóng lịch cũ và xác nhận lịch mới theo chính sách. Quy tắc này dựa vào dòng và lần điều phối, không chỉ kiểm tra trùng tên hoặc trùng giờ.

**Bài 2.** `NB-001` là hồ sơ chính; lưu quan hệ mã cũ `NB-099` cùng lý do, người duyệt và thời điểm gộp. Không cấp lại mã yêu cầu, chỉ định hoặc kết quả cũ và không gửi dịch vụ lại chỉ vì đã gộp hồ sơ. Phản hồi được đối chiếu bằng các mã nghiệp vụ ổn định và quan hệ mã cũ đã xác nhận, đồng thời kiểm tra đúng đối tác. Lưu giá trị định danh ban đầu trong dấu vết, không sửa bản nhận gốc. Gộp hồ sơ không mở quyền cho B1 xem mọi lượt khám của hồ sơ chính. Nếu chỉ có tên giống nhau mà chưa xác minh, không thực hiện gộp và không gắn kết quả tự động.

**Bài 3.** Khi mới gửi đề nghị, trạng thái là yêu cầu hủy, chưa hoàn tất hủy. Bản sao xác nhận tiếp nhận cũ không được làm lùi trạng thái hoặc phát sinh khoản phải trả. Sau khi hủy được xác nhận, lập và thực hiện hoàn 250.000 VND, điều chỉnh phải thu Q còn 0 và hỗ trợ A còn 0, không còn nghĩa vụ 600.000 VND với B1 theo giả định của ca. Giữ lịch sử thu và hồ sơ hoàn. Chỉ báo “đã hoàn” khi có xác nhận hoàn thành công. Nếu hoàn lỗi, thể hiện đã hủy dịch vụ nhưng còn chờ hoàn tiền.

**Bài 4.** Lưu hai phiên bản phân biệt, không phải ba bản do gửi lặp. `v1` còn trong lịch sử với trạng thái đã được thay thế; `v2` chỉ trở thành bản hiện hành theo bước tiếp nhận/phê duyệt đã cấu hình. Màn hình xem phải chỉ rõ phiên bản, nguồn và thời điểm, không ghi đè âm thầm lên nội dung cũ. Ghi nhận việc thông báo lại theo chính sách đối với những bên đã nhận bản trước. Vẫn chỉ có một `LN-01`, không tạo khoản thu hoặc khoản phải trả thứ hai vì có `v2`.

**Bài 5.** Mở hai ngoại lệ riêng: sai địa điểm và chênh 20.000 VND. Không sửa B1 thành B2, không tự tăng khoản phải trả lên 620.000 VND và không chuyển chênh lệch cho người bệnh. Giữ bản gốc, giao người có thẩm quyền xác minh căn cứ điều phối và chứng từ. Hệ thống chỉ ghi nhận điều chỉnh sau khi có quyết định và dấu vết phù hợp; kết quả xử lý một ngoại lệ không mặc nhiên giải quyết ngoại lệ còn lại.

| Phiếu ngoại lệ | Người phụ trách theo vai trò giả lập | Bằng chứng và điều kiện đóng |
|---|---|---|
| `EX-SITE-301`: B2 khác B1 đã chốt | Điều phối, chuyển người có quyền phê duyệt đổi cơ sở | Giữ xác nhận B2 và `SNAP-301`; chỉ đóng khi có quyết định có căn cứ về sai lệch và sự kiện xử lý, không sửa bản nhận gốc |
| `EX-PRICE-301`: 620.000 khác 600.000 VND | Đối soát, chuyển người có quyền duyệt điều chỉnh giá | Giữ chứng từ và `HD-01-v1`; chỉ đóng khi có chứng từ sửa hoặc quyết định điều chỉnh được duyệt và thông báo cần thiết |

Trong lúc chờ, giữ chứng từ tranh chấp ở hàng chờ đối soát, không thanh toán tự động 620.000 VND; phần người bệnh chịu chưa thay đổi. Chỉ có quyết định xử lý sai địa điểm chưa đủ để chấp nhận giá mới.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Đối tác là bên của thỏa thuận; cơ sở được chỉ định là địa điểm cụ thể được phép nhận dòng đó. Một đối tác có thể có nhiều địa điểm nhưng phạm vi không giống nhau, nên chọn đúng tên đối tác chưa bảo đảm B2 được phép thực hiện.
2. Hồ sơ nhận diện người, lịch chỉ phản ánh giữ chỗ. Cần chuỗi lượt khám, chỉ định, dòng, yêu cầu/lần điều phối và mã đối tác để phân biệt nhiều dịch vụ của cùng người; tên hoặc giờ hẹn không thay thế được các liên kết này.
3. Không sửa địa điểm lịch sử. Phải kiểm tra thỏa thuận và quyết định có tiếp tục phần đã nhận hay dừng/điều phối lại, xử lý lịch, giá, quyền lợi và quyền truy cập; nếu đổi thì tạo lần mới có căn cứ thay vì xóa dấu vết B1.
4. Không. Hứa xem xét là dự kiến, không phải chấp thuận hay tiền đã nhận. Cần trạng thái chờ, nguồn và người theo dõi; phần người bệnh chịu chỉ thay đổi theo quy tắc và xác nhận phù hợp, không tự gánh khoản chưa được Q chấp thuận.
5. Không. Tiền B1 nhận không phải tiền A đã nhận; phải xác định bên thu gốc và thỏa thuận xử lý hoàn. A có thể lưu trạng thái được B1 xác nhận để điều phối, nhưng không tự tạo giao dịch tiền của mình khi không có căn cứ.
6. Nhật ký kết quả giữ mã dòng, nguồn, phiên bản, người tiếp nhận/công bố và thời điểm; nhật ký tài chính giữ chứng từ, giá hợp đồng, phân bổ, quyết định đối soát và giao dịch. Hai chuỗi liên kết qua cùng dòng nhưng có điều kiện phê duyệt riêng, vì đúng kết quả không có nghĩa số 620.000 VND được chấp nhận thay cho 600.000 VND.

</details>

## 7. Tiêu chí nghiệm thu nghiệp vụ trọng tâm

Các tiêu chí sau giúp kiểm tra thiết kế gửi ngoài thay vì chỉ kiểm tra màn hình nhập liệu:

| Điều kiện kiểm thử | Kết quả phải quan sát được |
|---|---|
| Mã ngoài chưa có ánh xạ hợp lệ | Không phát hành yêu cầu; chỉ rõ dòng và dữ liệu còn thiếu |
| Địa điểm không nằm trong phạm vi cung ứng | Không cho chốt hoặc phát hành; có lý do có thể tra cứu |
| Danh mục đổi sau khi đã phát hành | Giao dịch cũ giữ ảnh chụp; thay đổi mới không âm thầm áp vào lịch sử |
| Đối tác chỉ nhận một phần chỉ định | Trạng thái và phần tài chính được quản lý theo từng dòng |
| Người dùng nhấn gửi hoặc thanh toán hoàn lại | Không tạo thêm đối tượng hay tiền trùng cho cùng ý định |
| Lịch hẹn được đổi | Có liên kết lần cũ và lần mới; không còn hai lịch hiệu lực trái chính sách |
| Gộp hồ sơ đã có yêu cầu gửi ngoài | Giữ liên kết, mã cũ và dấu vết; không phát sinh lại dịch vụ hoặc mở rộng quyền ngoài ý muốn |
| Hủy khi đã thu tiền | Phân biệt đã hủy với đã hoàn; giữ giao dịch gốc và các điều chỉnh |
| Bản kết quả không ghép được dòng | Chờ xác minh, không tự gắn vào người bệnh theo tên |
| Bản kết quả được điều chỉnh | Giữ bản trước; chỉ rõ bản hiện hành và lịch sử công bố |
| Đối tác truy cập yêu cầu của cơ sở khác | Bị từ chối ở mức dữ liệu và hành động, có nhật ký phù hợp |
| Chứng từ đối tác bị lặp hoặc sai giá | Không thanh toán trùng; tạo ngoại lệ đối soát theo từng dòng |

Khi nghiệm thu với các bên vận hành, nên đi trọn một đường từ hồ sơ người bệnh tới khoản phải trả, rồi đi ngược từ chứng từ đối tác về đúng dòng chỉ định. Nếu không truy ngược được, thiết kế vẫn thiếu căn cứ đối soát dù từng màn hình riêng lẻ hoạt động đúng.

## Checklist nghiệm thu

- [ ] Bộ cấu hình kiểm thử chỉ rõ mã dịch vụ, ánh xạ đối tác, B1, thời hạn và mốc áp dụng; thử thiếu ánh xạ không phát hành được.
- [ ] Từ `BILL-B1-301` truy ngược được đúng `LN-01`, lần điều phối, cơ sở được chọn và ảnh chụp giá, không cần ghép theo tên người bệnh.
- [ ] Kịch bản nhấn lại trả cùng tham chiếu và giữ đúng một lịch hiệu lực; đổi khung không tạo lịch thứ hai trái chính sách.
- [ ] Sau gộp `NB-099 → NB-001`, mã gốc và lịch sử còn tra cứu được; B1 vẫn bị từ chối khi truy cập lượt khám không được giao, kể cả qua đường dẫn trực tiếp.
- [ ] Báo cáo phân biệt 850.000 VND tổng phần chịu, 750.000 VND tiền thực nhận ở nhánh hoàn thành, 100.000 VND hỗ trợ và 600.000 VND phải trả B1; không coi hỗ trợ là tiền đã thu.
- [ ] Nhánh hủy không phí giữ giao dịch thu gốc, phải thu Q/hỗ trợ A điều chỉnh về 0 và hồ sơ hoàn 250.000 VND; hoàn lỗi vẫn còn công việc treo.
- [ ] Phản hồi chấp nhận cũ đến sau hủy không mở lại yêu cầu, không tạo thêm khoản phải trả; kết quả đến sau hủy được đưa vào ngoại lệ.
- [ ] Hai phiên bản kết quả được giữ với quan hệ thay thế; màn hình chỉ rõ bản hiện hành và có việc thông báo cho bên có quyền đã nhận bản cũ.
- [ ] Chứng từ 600.000 VND lặp không tạo nghĩa vụ mới; chứng từ 620.000 VND tại B2 tạo đủ hai ngoại lệ, không tự đẩy chênh lệch cho người bệnh.
- [ ] Mỗi ngoại lệ có người phụ trách, hạn xử lý theo chính sách giả lập và bằng chứng đóng; việc đóng điều phối không tự đóng công nợ chưa giải quyết.

## 8. Những câu hỏi cần chốt trước khi triển khai

- Với từng dịch vụ, ai phê duyệt danh sách địa điểm được nhận và các trường hợp thay thế? Danh sách đó có hiệu lực theo mốc nào?
- Mỗi bên coi sự kiện nào là tiếp nhận, thực hiện xong, đủ điều kiện công bố, đủ điều kiện ghi nhận công nợ? Có chứng cứ nào đi kèm?
- Khi đổi nơi, hủy hoặc đổi hẹn, bên nào phải xác nhận trước để tránh hai cơ sở cùng xử lý?
- Giá thu, giá trả đối tác và quyền lợi được chốt theo những mốc nào? Ai xử lý phần chưa được xác nhận?
- Trong từng mô hình thu, người bệnh trả cho ai? Khi có điều chỉnh, ai hoàn và dùng giao dịch nào để đối chiếu?
- Đối tác được nhận phần hồ sơ nào, trong thời gian nào và theo căn cứ nào? Sau khi gộp hồ sơ, quyền nào phải kiểm tra lại?
- Kết quả điều chỉnh được tiếp nhận, công bố lại và thông báo ra sao? Ai sở hữu công việc còn treo?
- Khi phản hồi trễ, trùng, sai mã hoặc sai địa điểm, hàng chờ ngoại lệ thuộc ai và được đóng bằng bằng chứng nào?

Điểm cốt lõi của phân tích dịch vụ gửi ngoài là giữ được **chuỗi trách nhiệm và liên kết có thể truy vết**: đúng người bệnh, đúng lượt khám, đúng dòng chỉ định, đúng cơ sở đã chọn, đúng phiên bản kết quả và đúng phần chi phí của từng bên. Gửi thành công một yêu cầu ra ngoài mới chỉ là một mốc trong chuỗi đó, chưa phải hoàn tất dịch vụ hay hoàn tất tài chính.

## Tài liệu tham khảo

Các trang chính thức dưới đây là bản HL7 FHIR R4 4.0.1 cố định để đối chiếu khái niệm, không được coi là phiên bản mới nhất hoặc quy định bắt buộc triển khai tại Việt Nam. Bộ quy tắc chọn nơi, phân bổ tiền, hủy không phí và cấp quyền trong bài là thiết kế giả lập cần được cơ sở xác nhận; các bảng nghiệp vụ không phải thông điệp FHIR có thể gửi nguyên dạng.

1. [HL7 FHIR R4 — HealthcareService](https://hl7.org/fhir/R4/healthcareservice.html)
   Tra cứu phân biệt tổ chức cung ứng, dịch vụ và địa điểm; các quan hệ với lịch hẹn, yêu cầu dịch vụ và danh mục đối tác hỗ trợ thiết kế mục 1–2.
2. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html)
   Tra cứu yêu cầu dịch vụ và liên kết chuyển tới bên cung ứng; lưu ý một ServiceRequest cho một thủ thuật/dịch vụ, nên không ánh xạ nguyên cả chỉ định nhiều dòng thành một tài nguyên mà không phân tích thêm.
3. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html)
   Tra cứu công việc, người phụ trách và trạng thái xử lý; dùng đối chiếu việc tách yêu cầu gốc khỏi công việc điều phối, không sao chép máy móc trạng thái học tập thành mã FHIR.
4. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html)
   Tra cứu thông tin báo cáo, liên kết yêu cầu và chủ thể; chỉ dùng để đối chiếu siêu dữ liệu tiếp nhận kết quả, không dùng nội dung chuyên môn làm hướng dẫn cho người học.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html)
   Tra cứu nhật ký sự kiện phục vụ an ninh, truy cập và trao đổi dữ liệu; hỗ trợ xác định dấu vết chia sẻ theo đối tượng, không thay thế toàn bộ sổ giao dịch tài chính.
6. [HL7 FHIR R4 — Invoice](https://hl7.org/fhir/R4/invoice.html)
   Tra cứu chứng từ có dòng dịch vụ, số lượng và giá; đối chiếu ranh giới giữa chứng từ tính tiền và yêu cầu chi trả, không suy từ hóa đơn ra tiền đã nhận hay quyền lợi bảo hiểm được duyệt.
