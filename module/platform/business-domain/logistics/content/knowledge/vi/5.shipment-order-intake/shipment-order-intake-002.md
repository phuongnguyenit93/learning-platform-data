# Tiếp nhận đơn từ cửa hàng, sàn thương mại điện tử và khách hàng doanh nghiệp

> Kênh gửi cho biết yêu cầu đến từ đâu, không tự chứng minh hàng đã được bàn giao. Phải giữ được dấu vết từ đơn nguồn đến phần hàng, kiện, vận đơn và lần giao, đồng thời tách xác nhận nhận dữ liệu khỏi chấp nhận dịch vụ, nhận giữ hàng và thu/nộp COD.

## Mục tiêu học tập

- Phân biệt đầu vào cửa hàng, sàn và doanh nghiệp theo đối tượng, phạm vi mã và quyền thay đổi.
- Lập bảng liên kết đơn nguồn–phần thực hiện–kiện–vận đơn–lần giao để trả kết quả đúng nguồn.
- Thiết kế phản hồi tách nhận dữ liệu, chấp nhận dịch vụ và xác nhận thực nhận hàng.
- Xử lý bản gửi lại, phiên bản cũ, hủy khi mất mạng và bảng kê nhận từng phần mà không tạo công việc trùng.
- Đối chiếu COD dự kiến, thực thu và thực nộp đúng phần hàng, không biến tiền chưa thu thành thiếu nộp.

Một cửa hàng có thể gửi yêu cầu bằng màn hình tạo đơn, một sàn gửi thông báo khi người bán chuẩn bị hàng, còn một doanh nghiệp gửi bảng kê cho cả đợt xuất kho. Ba đầu vào đều có thể dẫn đến lấy và giao hàng, nhưng không có nghĩa rằng chúng biểu thị cùng một đối tượng, có cùng người trả tiền hoặc cho phép sửa đổi theo cùng một cách. Tiếp nhận tốt phải biến dữ liệu từ từng nguồn thành **phạm vi dịch vụ được xác định**, rồi mới tổ chức nhận hàng thực tế.

Các tên kênh, mã, số tiền và chính sách trong bài là mô hình giả định để phân tích nghiệp vụ. Không coi chúng là đặc tả tích hợp hoặc điều kiện dịch vụ hiện hành của một sàn hay hãng vận chuyển cụ thể.

## 1. Đầu vào từ ba kênh khác nhau ở đâu?

| Góc nhìn | Cửa hàng | Sàn thương mại điện tử | Khách hàng doanh nghiệp |
|---|---|---|---|
| Người gửi yêu cầu | Nhân viên cửa hàng, hệ thống bán hàng hoặc kho của cửa hàng | Sàn hoặc hệ thống được sàn/người bán cho phép | Bộ phận vận tải, kho, điều phối hoặc hệ thống doanh nghiệp |
| Mã thương mại thường gặp | Mã đơn bán của một cửa hàng | Mã đơn của sàn trong phạm vi gian hàng; có thể có mã gói/phần thực hiện | Số đơn mua, đơn bán, lệnh xuất hoặc tham chiếu giao hàng theo khách |
| Đơn vị cần phân giải | Dòng hàng, kho xuất, đợt sẵn sàng và kiện | Đơn, phần hàng đã được phép xử lý, gói dự kiến và các thay đổi từ nguồn | Dòng bảng kê, điểm lấy/giao, lượng theo đơn vị tính và đợt xuất |
| Điểm dễ nhầm | Nhân viên bấm tạo lại sau khi màn hình báo chậm | Một thông báo được gửi lại; đơn có nhiều gói hoặc nhiều người bán | Tệp gửi lại có các dòng cũ lẫn dòng mới; số lượng dự kiến chưa phải thực xuất |
| Tiền cần làm rõ | Khách đã trả gì, còn thu gì; phí vận chuyển do ai trả | Tiền hàng đã thanh toán, tiền còn thu và phí được kênh phân bổ | Công nợ cước, thu hộ nếu có, bên thanh toán theo hợp đồng |
| Cách trả kết quả cần thống nhất | Mã yêu cầu và thông tin từng phần được chấp nhận | Mã liên kết tương ứng, kết quả xử lý đúng phạm vi được nguồn hiểu | Kết quả từng dòng, từng đợt, tổng số dòng có lỗi và phần được tiếp tục |

Đây là các câu hỏi khảo sát, không phải khẳng định rằng mọi cửa hàng nhập tay, mọi sàn dùng một giao thức hoặc mọi doanh nghiệp gửi tệp. Một khách có thể đồng thời dùng nhiều kênh; một người bán trên sàn có thể tự lập yêu cầu lấy hàng qua cửa hàng. Cần biết hai thông điệp đang đại diện cho **hai nhu cầu khác nhau hay hai cách biểu diễn cùng một nhu cầu**.

Không được dùng quy tắc đơn giản “cùng mã đơn thì gộp” hoặc “khác kênh thì tạo mới”. Quyết định phải dựa trên phạm vi định danh, quan hệ tham chiếu đã xác nhận và căn cứ chấp thuận của khách.

## 2. Phân biệt đơn nguồn, yêu cầu logistics, kiện, vận đơn và lần giao

Trong bài này, **đơn nguồn** là hồ sơ thương mại hoặc điều phối do bên gửi quản lý. **Yêu cầu logistics** là hồ sơ nội bộ biểu thị phần dịch vụ khách đề nghị thực hiện. Hai hồ sơ có liên kết nhưng không phải một bản sao đổi tên.

| Đối tượng | Câu hỏi được trả lời | Điều chưa được phép suy ra |
|---|---|---|
| Đơn nguồn | Khách muốn mua/bán/xuất phần hàng nào? | Đã đóng gói đủ hoặc đã được hãng nhận |
| Yêu cầu logistics | Ai đề nghị lấy/giao phần hàng nào, theo cấu hình nào? | Hàng đã đi vào mạng hoặc toàn bộ yêu cầu được chấp nhận |
| Kiện | Đơn vị vật lý nào được kiểm nhận, giữ và bàn giao? | Một kiện luôn tương ứng một đơn hoặc đã kiểm đủ nội dung bên trong |
| Vận đơn | Phạm vi dịch vụ vận chuyển và mã tra cứu nào được liên kết? | Tạo nhãn đồng nghĩa nhận hàng; một vận đơn chỉ có một kiện |
| Lần giao | Lượt thực hiện giao nào, với phần kiện nào, tạo kết quả gì? | Số bản tin giao bằng số lần giao thực tế |

Một đơn nguồn có thể được thực hiện qua hai kho, hai đợt sẵn sàng và nhiều vận đơn. Một vận đơn có thể chứa nhiều kiện. Một kiện có thể được giao lại trong lần tiếp theo; việc đó không tạo thêm nhu cầu hàng hoặc tăng số tiền COD phải thu.

Ở thời điểm tiếp nhận, danh sách kiện có thể chỉ là kế hoạch. Khi chưa đóng gói, không nên ép bên gửi bịa ra mã kiện đã chốt. Hồ sơ cần nêu rõ mức dữ liệu: dòng hàng được yêu cầu, số kiện dự kiến, cấu trúc kiện đã xác nhận hay kết quả thực nhận. Khi kho xác nhận đóng gói, liên kết được bổ sung hoặc thay đổi có lịch sử; không thay số “dự kiến” thành số “đã nhận” mà thiếu chứng từ.

Ví dụ, dòng đơn có 12 chiếc, dự kiến ba kiện, nhưng lúc lấy chỉ có hai kiện chứa tám chiếc. Chưa đủ dữ kiện để kết luận bốn chiếc đã mất. Phải xác định phần chưa xuất, phần chờ đóng gói và phạm vi dịch vụ thực sự được bên vận chuyển chấp nhận.

## 3. Hợp đồng dữ liệu đầu vào theo từng nguồn

“Hợp đồng dữ liệu” ở đây là bộ định nghĩa nghiệp vụ giữa hai bên: mỗi trường có nghĩa gì, thuộc đối tượng nào, ai có quyền gửi và trường hợp nào cần chờ xác minh. Không phải thiết kế mã tích hợp.

### 3.1. Nhận diện nguồn và người có quyền yêu cầu

Mỗi hồ sơ cần xác định được tối thiểu:

- Kênh, khách hàng và tài khoản/gian hàng hoặc đơn vị gửi tương ứng.
- Mã hồ sơ nguồn, mã phần thực hiện nếu có, mã thông điệp hoặc lượt gửi và phiên bản thay đổi.
- Người/tổ chức được phép tạo, sửa, hủy hoặc phê duyệt điều chỉnh.
- Điểm lấy, điểm giao, bên bàn giao, bên nhận và đầu mối liên hệ cho ngoại lệ.
- Mốc dữ liệu nguồn có hiệu lực và mốc hệ thống tiếp nhận; quy tắc xác định thứ tự thay đổi.

**Mã phải có phạm vi.** `SÀN-A / GIAN-01 / O-101` khác `SÀN-A / GIAN-02 / O-101`. Tham chiếu `PO-101` của doanh nghiệp X cũng không được dùng để nối tự động với đơn cửa hàng `PO-101`. Nếu nguồn cho phép mã tái sử dụng theo năm hoặc đợt thì phạm vi đó phải được thỏa thuận rõ.

Thông tin xác thực kênh chỉ trả lời một phần câu hỏi “ai gửi”. Quyền sửa địa chỉ, đổi COD hoặc yêu cầu hoàn sau khi đã lấy hàng vẫn cần kiểm theo khách, đối tượng, trạng thái và thẩm quyền. Không lấy một ghi chú tự do trong tệp làm lệnh ưu tiên vượt cấu hình được duyệt.

### 3.2. Phần hàng và điều kiện phục vụ

| Nhóm thông tin | Ý nghĩa cần chốt | Cách xử lý khi chưa đủ |
|---|---|---|
| Dòng hàng và lượng | Mã hàng, lượng, đơn vị tính; phần lượng của đợt yêu cầu | Chờ xác minh dòng thiếu đơn vị, không tự hiểu “2” là hai kiện |
| Nguồn xuất và sẵn sàng | Kho/điểm lấy, phần hàng sẵn sàng, lịch có thể bàn giao | Không hẹn lấy toàn đơn nếu một kho chưa có hàng |
| Người nhận và địa chỉ | Điểm giao thực, liên hệ, yêu cầu nhận thay hoặc lịch hẹn | Phân biệt thiếu địa chỉ với địa chỉ đã rõ nhưng ngoài vùng |
| Bao gói và đặc tính | Số kiện dự kiến/xác nhận, khối lượng, kích thước, yêu cầu xử lý | Đánh dấu mức khai báo; cân/đo thực tế là bước riêng |
| Sản phẩm dịch vụ | Phạm vi lấy–vận chuyển–giao–hoàn, lịch, giao tách và điều kiện khác | Đưa về chờ hoặc từ chối có lý do, không chọn ngầm dịch vụ gần giống |
| Mã liên kết | Mã đơn nguồn, phần hàng, kiện và mã đối tác đang có hiệu lực | Không tự gộp nhiều mã khi chưa xác định quan hệ |

Cùng địa chỉ và số điện thoại không đủ chứng minh hai đơn trùng nhau: một người có thể mua hai đơn khác nhau trong ngày. Ngược lại, thay một ký tự trong cách ghi địa chỉ cũng không đủ chứng minh đây là nhu cầu mới. Dữ liệu dùng để tìm nghi vấn và mở đối chiếu, không tự thay quyết định nghiệp vụ.

### 3.3. Tiền hàng, COD và cước là các nghĩa vụ khác nhau

Cần trả lời riêng: tiền hàng còn phải thu bao nhiêu, COD thuộc phần hàng nào, phí vận chuyển do ai trả, phí có được cộng vào khoản thu ở cửa không, tiền được trả cho ai và bảng kê nào dùng để đối soát.

Một đơn có tổng giá bán 800.000 đồng nhưng khách đã thanh toán đủ có thể có COD bằng 0. Không được lấy giá bán hoặc tổng hóa đơn làm COD mặc định. Nếu chưa biết tiền đã trả có áp dụng cho phần hàng nào, phải giữ trạng thái chờ xác minh tài chính, không suy từ nhãn “đã thanh toán” thiếu phạm vi.

Với giao một phần, cần cấu hình được chấp nhận về phân bổ tiền. Hai kiện có giá trị khác nhau không mặc nhiên thu mỗi kiện một nửa. Cước khách trả sau theo hợp đồng doanh nghiệp không được cộng vào COD của người nhận nếu chưa có thỏa thuận. Việc tạo yêu cầu thành công cũng chưa phát sinh bằng chứng nhân viên đã thu tiền.

## 4. Các lớp xác nhận trong tiếp nhận và ý nghĩa của từng lớp

| Lớp xác nhận | Bằng chứng tối thiểu theo mô hình bài học | Có thể báo gì cho nguồn? | Không được báo gì? |
|---|---|---|---|
| Đã nhận dữ liệu | Có hồ sơ tiếp nhận, định danh nguồn và mốc nhận | Đã nhận, đang kiểm tra; trả tham chiếu truy vấn | Dịch vụ đã được chấp nhận hoặc xe chắc chắn đến |
| Dữ liệu đủ để xét | Các trường cần thiết đã hợp lệ, liên kết không xung đột | Đủ dữ liệu để xét, hoặc chỉ rõ phần còn thiếu | Đã nhận giữ kiện |
| Chấp nhận dịch vụ | Khả năng phục vụ, phạm vi và điều kiện được xác nhận | Phần nào được chấp nhận, mã và điều kiện tương ứng | Toàn bộ bảng kê đã được chấp nhận khi còn dòng chờ |
| Đã tổ chức lấy | Có nhiệm vụ và kế hoạch lấy đúng phạm vi | Đã lên kế hoạch/đã phân công theo ý nghĩa thống nhất | Đã lấy đủ hàng |
| Đã nhận hàng thực tế | Bên nhận xác nhận phạm vi kiện và ngoại lệ trên chứng từ | Kiện nào đã nhận, kiện nào chưa nhận | Đã nhận đủ theo số dự kiến nếu kiểm thiếu |

Không phải hệ thống nào cũng dùng đúng năm trạng thái này. Điều phải thống nhất là **nghĩa của xác nhận** và căn cứ chuyển giữa các lớp. Một thông báo kỹ thuật thành công không được biến thành xác nhận đã nhận hàng.

```mermaid
flowchart TD
    A["Nhận yêu cầu và căn cứ nguồn"] --> B["Định danh khách, đơn và phần hàng"]
    B --> C["Kiểm bản gửi lại, phiên bản và liên kết"]
    C --> D{"Đủ dữ liệu và thẩm quyền?"}
    D -->|Chưa| E["Giữ phần chờ, trả lý do và người xử lý"]
    E --> B
    D -->|Đủ| F["Đối chiếu dịch vụ, địa bàn và COD"]
    F --> G{"Có thể chấp nhận phạm vi này?"}
    G -->|Không| H["Từ chối hoặc trình phương án cần chấp thuận"]
    G -->|Có| I["Ghi phạm vi dịch vụ và mã tham chiếu"]
    I --> J["Tổ chức lấy và nhận kiểm từng kiện"]
    J --> K["Ghi nhận thực nhận và phần chưa bàn giao"]
    K --> L["Giao theo lần và POD đúng phạm vi"]
    L --> M["Trả kết quả nguồn, đối soát COD riêng"]
```

Dữ liệu chờ của một dòng không nhất thiết chặn mọi dòng khác. Nhưng chấp nhận từng phần chỉ được thực hiện khi mô hình nguồn và thỏa thuận dịch vụ cho phép, các phần độc lập được và bên gửi nhận được kết quả chính xác. Không tự tách nếu các dòng thuộc một bộ hàng bắt buộc giao chung hoặc có tổng COD chưa thể phân bổ.

## 5. Chống tạo trùng và giữ đúng thứ tự thay đổi

### 5.1. Bản gửi lại khác yêu cầu sửa và nhu cầu mới

Ba tình huống cần xử lý khác nhau:

1. **Cùng thông điệp và cùng nội dung được gửi lại:** trả kết quả hoặc tiến độ đã có, không tạo thêm yêu cầu/vận đơn/nhiệm vụ lấy.
2. **Cùng thông điệp nhưng nội dung khác:** ghi xung đột, giữ hai nội dung có dấu vết và yêu cầu nguồn xác minh; không âm thầm chọn bản sau.
3. **Thông điệp thay đổi hợp lệ:** nối vào đúng hồ sơ gốc, kiểm phiên bản và quyền thay đổi; có thể chấp nhận, chờ hoặc từ chối thay đổi trong khi hồ sơ gốc vẫn tồn tại.

Quy tắc nhận diện trùng cần được thống nhất theo nguồn. Một mã thông điệp có thể chỉ duy nhất trong phạm vi tài khoản; bảng kê có thể có mã tệp, mã dòng và số phiên bản riêng. Định danh lần gửi giúp chống gửi lại; định danh nhu cầu logistics giúp tránh hai hệ thống của cùng khách đồng thời tạo cùng phần hàng. Hai lớp này không thay thế nhau.

Nếu cửa hàng gửi trực tiếp yêu cầu cho một đơn đã được sàn tổ chức vận chuyển, cần kiểm bên có quyền đặt dịch vụ và quan hệ giữa hai yêu cầu. Không gộp chỉ vì cùng mã đơn, cũng không tự đặt thêm dịch vụ. Đưa phần nghi vấn vào đối chiếu, giữ mã của cả hai nguồn, xác nhận yêu cầu nào có hiệu lực và yêu cầu nào là liên kết theo dõi.

### 5.2. Thời điểm đến không quyết định phiên bản nghiệp vụ

Nếu bản v3 đã được chấp nhận rồi mới đến v2, không dùng v2 để hoàn tác địa chỉ hoặc COD. Nếu nguồn không có số phiên bản đáng tin, phải có cơ chế thống nhất khác như tham chiếu quyết định, mốc hiệu lực và xác nhận đối chiếu. Không tự coi ngày giờ trên máy người gửi là thứ tự chuẩn mà không xét nguồn và múi giờ.

Cần lưu được ít nhất nội dung nguồn có liên quan, mốc nguồn phát sinh, mốc nhận, kết quả kiểm và quyết định áp dụng. Một sửa đổi đến muộn có thể ảnh hưởng phần việc chưa làm nhưng không được viết lại việc hàng đã giao hoặc tiền đã thu có chứng cứ.

### 5.3. Bảng kê doanh nghiệp cần kết quả từng dòng

Với tệp 100 dòng, “đã nhận tệp” chỉ xác nhận đã có dữ liệu. Kết quả nghiệp vụ phải thể hiện bao nhiêu dòng được chấp nhận, bao nhiêu chờ, bao nhiêu từ chối và mã tham chiếu của từng dòng. Nếu chỉ 98 dòng có thể tiếp tục, phải biết hai dòng còn lại có ảnh hưởng đến tổng hàng/tiền hoặc điều kiện giao chung không.

Khi khách sửa hai dòng rồi gửi lại toàn tệp, phải đối chiếu với những dòng đã được chấp nhận để không đặt lại 98 nhiệm vụ lấy. Khi một tệp có hai dòng cùng khóa nhưng khác lượng, cần giữ xung đột, không chỉ lấy dòng cuối hoặc cộng lượng. Cũng không dùng số thứ tự dòng làm danh tính bền vững nếu việc chèn dòng làm thay đổi toàn bộ số thứ tự.

## 6. Sửa, hủy và bổ sung sau tiếp nhận

| Yêu cầu thay đổi | Trước chấp nhận dịch vụ | Sau chấp nhận nhưng chưa nhận hàng | Sau khi đã nhận giữ kiện |
|---|---|---|---|
| Sửa liên hệ/địa chỉ | Kiểm lại dữ liệu và vùng phục vụ | Kiểm tác động lịch, cước, phân công; trả kết quả sửa riêng | Kiểm quyền và khả năng đổi hướng; giữ trách nhiệm nhận giữ và lịch sử |
| Đổi COD | Xác minh căn cứ và phạm vi thanh toán | Kiểm giao tách, dữ liệu đã chuyển cho đội lấy/giao và điều kiện có hiệu lực | Không ghi đè khoản đã thu; xin xử lý phần chưa thu hoặc lập điều chỉnh có căn cứ |
| Hủy một phần | Loại khỏi đề nghị nếu hợp lệ, giữ dấu vết | Hủy đúng phạm vi nhiệm vụ và phản hồi; ngăn lấy hàng theo bản cũ | Xử lý dừng/đổi hướng/hoàn theo quyết định; không xóa kiện khỏi mạng |
| Thêm phần hàng | Tạo phiên bản hoặc phạm vi bổ sung rõ ràng | Xét khả năng phục vụ, lượng và tiền tăng thêm | Không nhét vào phạm vi đã nhận để coi đã kiểm đủ; cần một bàn giao bổ sung |

Một yêu cầu hủy có thể đã được nhận dữ liệu nhưng chưa có hiệu lực. Nếu nhân viên lấy mất mạng vẫn dùng danh sách cũ, thực tế nhận hàng có thể xảy ra trong khi yêu cầu hủy đang chờ xử lý. Hồ sơ phải trả lời: ai đang giữ kiện, việc nhận đó đã được xác minh chưa, chỉ dẫn nào đã đến đội vận hành và ai quyết định bước tiếp theo. Không giải quyết bằng cách xóa cả yêu cầu và sự kiện nhận hàng.

Những thay đổi hợp lệ cũng cần phản hồi lại nguồn. Nếu bản nguồn nói “đã hủy” nhưng bên vận chuyển chỉ mới nhận đề nghị hủy, hai bên đang dùng nghĩa khác nhau. Cần mã kết quả và nội dung đủ rõ: hủy được phần chưa nhận, phần đã nhận chờ chỉ dẫn hoàn, hoặc từ chối thay đổi và nêu lý do.

## 7. Ví dụ hoàn chỉnh: ba nguồn cùng gửi yêu cầu trong một buổi

### 7.1. Dữ kiện và chính sách của dịch vụ giả định

Đơn vị vận chuyển `VC-X` tiếp nhận ba khách độc lập. Các số tiền của ba khách **không được cộng chung để quyết toán**, và đơn của các nguồn không có quan hệ gộp hàng.

| Nguồn | Dữ kiện đầu vào | Điều kiện đã được chốt |
|---|---|---|
| Cửa hàng `CH-01` | Đơn `O-101`, phiên bản 1, hai kiện A/B; A thu 300.000 đồng, B thu 500.000 đồng | Được giao riêng từng kiện; cước do cửa hàng trả riêng, không nằm trong COD |
| Sàn giả định `SAN-M`, gian hàng `GH-02` | Đơn cũng mang mã `O-101`, phần thực hiện `P-01`, một kiện M; tiền hàng đã trả đủ | COD 0; cước được xử lý theo cấu hình thanh toán riêng của gian hàng; không thu lại tiền hàng |
| Doanh nghiệp `DN-03` | Bảng kê `BK-17`, dòng ổn định `D-01`, tham chiếu `PO-900`, 20 thùng là 20 kiện dự kiến từ kho K tới kho nhận N | Cho phép nhận thành nhiều đợt; không thu COD; cước công nợ; kết quả phải trả theo dòng và đợt |

Các mã A/B/M chỉ là mã kiện giả định, không phải SSCC chuẩn. `VC-X` quy định nhận giữ chỉ có hiệu lực khi bên nhận xác nhận đúng kiện trong chứng từ bàn giao; có nhãn hoặc nằm trong danh sách lấy chưa đủ.

### 7.2. Nhật ký tiếp nhận và vận hành

| Mốc cùng ngày minh họa | Dữ kiện | Quyết định và dấu vết phải giữ |
|---|---|---|
| 08:00 | CH-01 gửi thông điệp `T-CH-01`, đơn O-101 v1 | Tạo yêu cầu `YC-CH-01`, xét dịch vụ và chấp nhận hai kiện dự kiến; ánh xạ vào vận đơn `VD-CH-01` |
| 08:02 | CH-01 gửi lại đúng T-CH-01 và cùng nội dung vì chưa thấy phản hồi | Trả lại kết quả YC-CH-01; không tạo vận đơn hoặc nhiệm vụ lấy thứ hai |
| 08:05 | SAN-M/GH-02 gửi O-101/P-01 trong `T-M-01` | Tạo `YC-M-01` và `VD-M-01` riêng, COD 0; không gộp với đơn của CH-01 |
| 08:20 | DN-03 gửi BK-17/D-01 v1: dự kiến 20 thùng | Chấp nhận phạm vi dịch vụ 20 kiện theo điều kiện nhiều đợt; tạo yêu cầu `YC-DN-01`, chưa ghi thực nhận 20 |
| 09:00 | Nhân viên lấy của CH-01 xác nhận thực nhận A và B theo `BG-CH-01`; thiết bị mất mạng | Ghi sự việc nhận hai kiện lúc 09:00 trên thiết bị; máy chủ chưa có đủ dữ liệu xác nhận tại mốc này |
| 09:03 | CH-01 gửi v2 xin hủy B; máy chủ nhận lúc 09:04 | Lưu đề nghị hủy, kiểm trạng thái; chưa phản hồi “hủy xong” khi chưa đối chiếu đội lấy |
| 09:10 | Máy chủ nhận BG-CH-01 có căn cứ hợp lệ lúc 09:00 | Xác nhận A/B đã vào nhận giữ; B chuyển sang chờ quyết định dừng/hoàn, không xóa B |
| 09:20 | Người có quyền chấp thuận hoàn B, giữ A đi giao; điều phối nhận được chỉ dẫn | Gắn quyết định với B, mở phạm vi hoàn và giữ COD B chưa thu bằng 500.000; không ghi đã hoàn ngay |
| 10:00 | Kho DN-03 chỉ bàn giao 18 mã kiện phân biệt; hai kiện chưa đóng gói | Ghi đợt nhận `BG-DN-01`: 18 thực nhận, hai chưa bàn giao; trả kết quả chi tiết cho D-01, không báo mất hai kiện |
| 10:05 | DN-03 gửi lại BK-17 v1, không thay dữ liệu | Không nhận thêm 20 hoặc 18 lần nữa; trả lại tham chiếu dòng và tình trạng đợt đã có |
| 11:00 | Kiện M của sàn được nhận đúng theo BG-M-01 | Chỉ từ mốc này mới xác nhận thực nhận M; tiền hàng đã trả vẫn không tạo khoản thu mới |
| 15:00 | A được giao trong `LG-A-01`, POD-A hợp lệ; thu `THU-A-01` 300.000 đồng | A đã giao, B đang hoàn; vận đơn CH-01 có kết quả hỗn hợp; COD thực thu 300.000 |
| 15:30 | M được giao trong `LG-M-01`, POD-M hợp lệ; không thu tiền | Kiện M đã giao, COD 0; không suy từ O-101 của cửa hàng sang kết quả của M |
| 16:00 | Thiết bị gửi lại sự kiện giao A cùng định danh; sau đó gửi một sự kiện phân công cũ | Giữ lịch sử, không tạo lần giao/khoản thu thứ hai; bản tin cũ không kéo A về đang giao |
| 17:00 | Bảng kê nộp THU-A-01 ghi quỹ thực nhận 290.000 đồng | Mở chênh lệch thiếu nộp 10.000 đồng, không giảm số thực thu A hoặc cộng 500.000 chưa thu của B vào thiếu nộp |

Ngày tiếp theo, B được chủ hàng xác nhận nhận hoàn bằng chứng từ đúng phạm vi. Khi đó mới ghi B đã nhận hoàn. Hai kiện còn lại của DN-03 được kho bàn giao trong đợt `BG-DN-02`; tổng thực nhận của dòng D-01 là 18 + 2 = 20 kiện, không phải 20 + 18 + 2.

### 7.3. Sản phẩm đầu ra: bảng liên kết và hồ sơ còn mở

| Phạm vi nguồn | Liên kết logistics | Kết quả tại 17:00 ngày đầu | Phần chưa được phép kết luận |
|---|---|---|---|
| CH-01/O-101 | YC-CH-01 → VD-CH-01 → A, B | A giao; B đang hoàn theo quyết định; một khoản thực thu 300.000 | Toàn đơn giao thành công; B đã về; tiền đã đối soát đủ |
| SAN-M/GH-02/O-101/P-01 | YC-M-01 → VD-M-01 → M | M giao, COD 0 | Có COD 800.000 chỉ vì trùng chuỗi O-101 |
| DN-03/BK-17/D-01/PO-900 | YC-DN-01 → đợt BG-DN-01 và danh sách 18 kiện | 18 thực nhận, hai chờ bàn giao | Đã lấy đủ 20 hoặc đã mất hai kiện trong mạng |
| THU-A-01 | A ↔ LG-A-01 ↔ POD-A ↔ bảng kê nộp | Thực thu 300.000; quỹ nhận 290.000; lệch 10.000 | Tiền thiếu là 510.000; sửa POD để cân tiền |

Một phản hồi nghiệp vụ cho CH-01 cần truyền được: v1 được chấp nhận, bản gửi lại đã liên kết về hồ sơ cũ, đề nghị hủy v2 đã được xử lý thành chỉ dẫn hoàn B vì có chứng cứ nhận hàng trước đó, A có kết quả giao riêng. Không trả một trạng thái “hoàn tất” thiếu đối tượng.

Với doanh nghiệp, phản hồi D-01 cần tách lượng dịch vụ đã chấp nhận, lượng đã nhận và lượng còn phải bàn giao. Với sàn, trả đúng quan hệ đơn–phần thực hiện–kiện theo ý nghĩa mà hai bên thỏa thuận; không dùng trạng thái nội bộ của vận đơn để ghi đè trạng thái thanh toán thương mại.

### 7.4. Vì sao chọn các quy tắc này?

1. **Phạm vi định danh ngăn nối nhầm khách:** hai chuỗi O-101 thuộc hai nguồn khác nhau không dùng chung kết quả giao hoặc nghĩa vụ tiền.
2. **Tách dữ liệu và hàng vật lý ngăn xác nhận sớm:** bản kê 20 kiện không chứng minh đã nhận 20; nhờ đó hai kiện chưa đóng không bị gán nhầm là mất trong mạng.
3. **Giữ thời điểm sự việc và mốc biết dữ liệu giải thích được hủy muộn:** tại 09:04 cần chờ đối chiếu; sau 09:10 có căn cứ xác định việc nhận đã xảy ra trước đề nghị hủy. Cả hai mốc báo cáo đều có thể tái dựng.
4. **COD theo phần hàng tránh thu và báo thiếu giả:** B chưa giao nên 500.000 chưa thành thực thu; chỉ 10.000 chênh giữa khoản thu A và số quỹ nhận là khoản thiếu nộp của bộ dữ liệu.

Nếu BG-CH-01 không đủ tin cậy hoặc có hai hồ sơ mâu thuẫn về việc B đã nhận, không tự chọn máy chủ hay thiết bị là đúng. Giữ B trong phạm vi cần xác minh, nêu bên báo đang giữ, yêu cầu căn cứ và chưa chốt hủy/hoàn thành công. Đây là nhánh ngoại lệ khác với tình huống đã xác minh ở bảng trên.

## 8. Quy tắc nghiệm thu có thể kiểm chứng

| Mã | Tình huống kiểm | Kết quả đạt |
|---|---|---|
| TN-01 | Hai khách gửi cùng chuỗi mã đơn | Có hai định danh theo nguồn; không chia sẻ kiện, POD hoặc COD |
| TN-02 | Gửi lại cùng thông điệp và cùng nội dung | Có một nhu cầu được xử lý; phản hồi liên kết đúng kết quả cũ |
| TN-03 | Cùng thông điệp nhưng sửa nội dung | Xung đột được ghi, không tạo mới âm thầm hoặc ghi đè dữ liệu đã chấp nhận |
| TN-04 | Một đơn nguồn có hai đợt/kho xuất | Mỗi phần lượng liên kết được với đợt tương ứng; không đánh dấu lấy đủ từ một đợt |
| TN-05 | Hai dòng bảng kê chờ, các dòng khác hợp lệ | Phản hồi chi tiết; chỉ cho tiếp tục phần độc lập khi chính sách cho phép |
| TN-06 | Đơn được báo trả trước nhưng tiền có phạm vi không rõ | Không tự tính COD; có lý do chờ và người xử lý |
| TN-07 | Hủy B đến trong khi thiết bị lấy mất mạng | Kiểm nhận thực tế và quyền xử lý; không xóa lịch sử hoặc khẳng định hủy xong quá sớm |
| TN-08 | Bản cũ tới sau bản sửa đã chấp nhận | Không hạ phiên bản hoặc khôi phục chỉ dẫn cũ; giữ dấu vết bản đến muộn |
| TN-09 | Quét lại cùng mã kiện và gửi lại sự kiện nhận | Số kiện thực nhận là số đối tượng được chấp nhận, không phải lượt quét/gửi |
| TN-10 | Giao A, hoàn B trong cùng vận đơn | Kết quả hỗn hợp, COD đúng phần A; B chỉ đã hoàn khi có xác nhận nhận hoàn |
| TN-11 | Tiền quỹ nhận khác số nhân viên thu | Có hồ sơ chênh lệch đúng khoản, không sửa kết quả hàng hoặc tiền dự kiến để cân |
| TN-12 | Nguồn chưa nhận được phản hồi cuối | Tra được kết quả hiện hành theo tham chiếu và có thể gửi lại phản hồi mà không tạo nghiệp vụ mới |

Các bài kiểm cần đối chiếu cả kết quả hiển thị, liên kết hồ sơ và chứng từ. Chỉ đếm số vận đơn tạo được chưa chứng minh tiếp nhận đúng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng mã đơn nguồn làm khóa toàn mạng | Trùng mã giữa gian hàng/khách dẫn đến nối nhầm POD, COD | Gắn nguồn cấp, khách/gian hàng và loại đối tượng; lưu ánh xạ có căn cứ |
| Trả “thành công” ngay khi nhận thông điệp mà không giải thích nghĩa | Khách tưởng đã được nhận dịch vụ hoặc lấy hàng | Tách xác nhận dữ liệu, quyết định dịch vụ và thực nhận; ghi rõ phạm vi |
| Mọi lần gửi lại đều tạo vận đơn mới | Hai người đi lấy cùng hàng, phát sinh cước hoặc thu trùng | Nhận diện lần gửi lại và nhu cầu logistics riêng; trả tham chiếu cũ |
| Đơn sàn ghi trả trước nhưng vẫn lấy tổng giá trị làm COD | Người nhận bị yêu cầu thanh toán lần nữa | Xác định số còn thu theo nguồn có thẩm quyền và phần hàng; giữ cước riêng |
| Nhập tệp xong báo cả tệp hợp lệ dù có dòng lỗi | Kho chuẩn bị hàng không được phục vụ hoặc bỏ sót dòng chờ | Trả kết quả từng dòng, lượng và quyền tiếp tục từng phần |
| Hủy đơn là xóa mọi kiện và chứng từ | Mất trách nhiệm đối với hàng đã vào mạng | Tách đề nghị hủy và quyết định; xử lý dừng/hoàn theo thực trạng và giữ lịch sử |
| Chọn bản đến sau cùng làm chỉ dẫn đúng nhất | Bản gửi muộn khôi phục địa chỉ/COD đã hết hiệu lực | Kiểm phiên bản hoặc căn cứ hiệu lực; lưu quyết định áp dụng riêng |
| Số kiện dự kiến được dùng như số đã nhận | Không phát hiện thiếu bàn giao, hoặc báo thất thoát nhầm | Lưu số dự kiến/xác nhận/thực nhận riêng; kiểm theo tập mã và chứng từ |

## Bài thực hành

Các bài dưới đây độc lập với ví dụ chính và với nhau. Không cộng số tiền hay lượng hàng giữa các bài.

1. **Hai nguồn trùng chuỗi mã.** Cửa hàng C1 gửi đơn `X-09`, hai kiện K1/K2 với COD 200.000 và 450.000 đồng. Sàn S1/gian G1 gửi đơn cũng tên `X-09`, một kiện M1 đã trả đủ tiền hàng. Trong cùng buổi, C1 gửi lại hai lần đúng thông điệp ban đầu, còn S1 gửi một thay đổi liên hệ có tham chiếu đến phần thực hiện P1. Hãy lập bảng định danh và phản hồi, cho biết có bao nhiêu nhu cầu, những khoản COD nào cần giữ và điều kiện để thay liên hệ.
2. **Bảng kê nhận từng phần.** Doanh nghiệp D2 gửi bảng kê BK2 gồm dòng A yêu cầu 12 thùng và dòng B yêu cầu sáu kiện. Cho phép xử lý từng dòng và nhiều đợt, không có COD. Dòng A có đủ thông tin; dòng B chưa có địa chỉ giao. Nhân viên lấy nhận chín mã thùng khác nhau của A, quét lại một mã ba lần. Sau đó khách gửi lại nguyên tệp rồi gửi bản bổ sung địa chỉ B. Lập kết quả từng dòng và số thực nhận; nêu phần còn chờ cùng cách tránh đặt nhiệm vụ trùng.
3. **Hủy đến trước khi máy chủ biết đã lấy.** Cửa hàng C3 có hai kiện A/B, COD được phép thu tách lần lượt 250.000 và 700.000 đồng. A/B được nhân viên xác nhận nhận lúc 10:00 trên thiết bị mất mạng. Yêu cầu hủy B được máy chủ nhận 10:02; chứng từ lấy hợp lệ được xác minh lúc 10:10. Người có quyền chấp thuận hoàn B lúc 10:20. A giao thành công và thu 250.000; bảng kê nộp quỹ nhận 240.000. Lập kết quả tại 10:05 và sau đối chiếu cuối ngày; ghi rõ phần hàng, tiền và quyết định còn mở.

4. **Đối chiếu phiên bản bảng kê khi đã nhận một phần.** Doanh nghiệp D4 gửi BK4, dòng ổn định D7 v1, đề nghị năm kiện COD 0; hãng đã chấp nhận dịch vụ cả năm kiện nhưng chỉ nhận bốn mã kiện lúc 08:30, kiện thứ năm còn tại kho người gửi. Lúc 08:40, cùng mã thông điệp T4-v1 được gửi lại với lượng sửa thành sáu. Lúc 08:45, nguồn gửi thông điệp mới T4-v2 có tham chiếu D7 và đề nghị nâng tổng lên sáu; phần tăng thêm cần xét năng lực, chưa được duyệt tại 09:00. Tệp v2 chèn một dòng khác phía trên khiến D7 đổi số thứ tự hiển thị nhưng không đổi mã dòng. Quy tắc đã thỏa thuận: đề nghị tăng lượng chưa được chấp nhận không hủy phạm vi cũ; xử lý từng dòng độc lập. Hãy lập bảng kết quả tại 09:00 cho hai lượt gửi, lượng được chấp nhận/thực nhận/còn chờ; nêu cách tổ chức nhiệm vụ không trùng và ba tiêu chí nghiệm thu.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Hai nguồn trùng chuỗi mã.** Có hai nhu cầu độc lập, không phải bốn vì hai bản gửi lại của C1 không thêm hàng. Bảng liên kết tối thiểu:

   | Phạm vi nguồn | Phạm vi logistics cần giữ | Tiền và phản hồi |
   |---|---|---|
   | C1 / X-09 | Một yêu cầu liên kết K1, K2; hai lượt gửi lại quay về cùng yêu cầu | K1: 200.000, K2: 450.000 đồng; phản hồi lại tham chiếu đang có |
   | S1 / G1 / X-09 / P1 | Một yêu cầu riêng liên kết M1 và phần thực hiện P1 | COD 0 theo căn cứ đã trả đủ; không dùng tiền của C1 |

   Thay liên hệ chỉ được áp cho hồ sơ S1/G1 sau khi kiểm quyền gửi, hiệu lực thay đổi, địa bàn và nhiệm vụ đã phân công. Nếu tác động lịch hoặc đội giao, phải có quyết định áp dụng và phản hồi về nguồn, không chỉ thay chữ trên hồ sơ. Không tự nhận rằng thay liên hệ luôn được chấp thuận.

2. **Bảng kê nhận từng phần.** Kết quả phải giữ riêng hai dòng:

   | Dòng | Phạm vi đề nghị | Phạm vi được chấp nhận | Thực nhận và phần còn mở |
   |---|---:|---|---|
   | A | 12 thùng | Được xét/chấp nhận theo điều kiện đã đủ | Chín thùng thực nhận; ba thùng chưa bàn giao |
   | B | Sáu kiện | Chờ dữ kiện địa chỉ | Chưa có căn cứ nhận hàng; sau bổ sung còn phải xét vùng và dịch vụ |

   Các lượt quét lại không làm chín mã trở thành 12 mã khác nhau. Tệp lặp trả kết quả theo BK2 và danh tính dòng bền vững, không đặt lại nhiệm vụ A. Bản bổ sung nối B hiện hữu; chỉ sau khi kiểm và chấp nhận B mới tổ chức lấy đúng phạm vi B. Không gọi ba thùng còn ở người gửi là mất trong mạng.

3. **Hủy đến trước khi máy chủ biết đã lấy.** Hai mốc cần tách rõ:

   | Mốc dữ liệu | A/B và quyết định được kết luận | Tiền |
   |---|---|---|
   | 10:05 | Có đề nghị hủy B đã nhận lúc 10:02, đang đối chiếu đội lấy; chưa có căn cứ máy chủ chấp nhận BG lúc 10:10 | Chưa đủ dữ kiện kết luận thực thu hoặc thiếu nộp |
   | Sau xác minh 10:10 và quyết định 10:20 | Có bằng chứng nhận giữ A/B từ 10:00; B chuyển sang luồng hoàn được chấp thuận, không bị xóa | COD B 700.000 chưa thu, không tự ghi khoản thu |
   | Sau đối chiếu cuối ngày | A giao có bằng chứng; B mới có quyết định hoàn, chưa có chứng từ nhận hoàn | A thực thu 250.000, quỹ nhận 240.000, thiếu nộp 10.000 đồng |

   Việc hệ thống biết muộn không thay đổi thời điểm nhận đã được xác minh. Phải giao người xử lý chênh tiền 10.000 và theo dõi B tới khi có bằng chứng kết thúc hoàn; không sửa POD A hay ghi thiếu 710.000 để làm khớp trạng thái.

4. **Đối chiếu phiên bản bảng kê khi đã nhận một phần.** Không dùng thứ tự dòng mới hoặc bản đến sau cùng làm căn cứ tăng lượng:

   | Hồ sơ hoặc đại lượng tại 09:00 | Kết quả đúng |
   |---|---|
   | T4-v1 gửi lại với nội dung khác | Xung đột với thông điệp gốc; lưu hai nội dung và phản hồi cần xác minh, không áp lượng sáu từ bản này |
   | T4-v2 / BK4 / D7 | Là đề nghị sửa có tham chiếu, đang chờ xét phần tăng một kiện; không coi đã chấp nhận sáu |
   | Tổng phạm vi dịch vụ đã chấp nhận | Năm kiện của v1 vẫn có hiệu lực theo giả định đề bài |
   | Thực nhận | Bốn mã kiện khác nhau có bằng chứng từ 08:30 |
   | Phần chưa bàn giao trong cam kết cũ | Một kiện; không có căn cứ gọi là mất |
   | Phần tăng chưa được chấp nhận | Một kiện thêm, chờ quyết định năng lực; tách khỏi một kiện còn mở của v1 |

   Nhiệm vụ đang có cho bốn kiện không được tạo lại. Một kiện còn chờ bàn giao thuộc phạm vi cũ cần được điều phối theo kế hoạch hiện hữu; nếu phần tăng được duyệt thì bổ sung đúng một kiện bằng liên kết thay đổi có căn cứ, không đặt nhiệm vụ mới cho toàn bộ sáu. Chèn dòng chỉ đổi cách trình bày; BK4/D7 vẫn là danh tính đối chiếu.

   Ba tiêu chí nghiệm thu: **(a)** gửi nội dung khác với T4-v1 không đổi phạm vi đã chấp nhận; **(b)** xét T4-v2 giữ được riêng năm đã chấp nhận, bốn thực nhận, một còn mở và một chờ duyệt; **(c)** nhập lại tệp sau đổi số thứ tự vẫn liên kết D7 và không tạo nhận giữ hay nhiệm vụ trùng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã đơn giống nhau từ hai nguồn không đủ để gộp yêu cầu, nhưng khác kênh cũng không luôn chứng minh là hai nhu cầu mới?
2. Phản hồi “đã nhận dữ liệu” khác gì “đã chấp nhận dịch vụ” và “đã nhận hàng thực tế”?
3. Vì sao mã thông điệp và mã nhu cầu logistics cần được giữ riêng?
4. Nếu nguồn báo đã trả tiền nhưng chưa rõ phần hàng được thanh toán, có nên tự đặt COD bằng 0 không?
5. Khi một dòng bảng kê còn lỗi, trong điều kiện nào các dòng khác được phép tiếp tục?
6. Sau khi kiện đã được nhận giữ, yêu cầu hủy từ nguồn cần làm phát sinh việc gì thay vì xóa kiện?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Cần phạm vi nguồn và quan hệ tham chiếu.** Hai khách có thể dùng cùng chuỗi mã cho hai giao dịch độc lập; ngược lại, một cửa hàng có thể gửi trực tiếp phần hàng đã được sàn đặt vận chuyển. Phải kiểm khách, tài khoản/gian hàng, phần thực hiện, quyền đặt dịch vụ và liên kết đã xác nhận trước khi gộp hoặc tạo mới.
2. **Ba kết luận dùng ba loại căn cứ.** Nhận dữ liệu chỉ chứng minh đã lưu yêu cầu; chấp nhận dịch vụ đòi hỏi điều kiện và khả năng phục vụ đúng phạm vi; nhận thực tế đòi hỏi bằng chứng bàn giao kiện. Không lớp nào tự chứng minh lớp tiếp theo đã hoàn tất.
3. **Chúng chặn hai kiểu trùng khác nhau.** Mã thông điệp giúp nhận ra cùng lần gửi được gửi lại; mã nhu cầu giúp tránh hai thông điệp/kênh cùng đặt công việc cho cùng phần hàng. Nhiều bản tin có thể liên quan một nhu cầu, không tương ứng nhiều vận đơn.
4. **Không khi căn cứ chưa đủ phạm vi.** Cần xác định khoản đã trả áp dụng cho dòng/kiện nào, số còn thu và cước do ai chịu. COD 0 chỉ được dùng khi có căn cứ đúng phần hàng; nhãn thanh toán thiếu phạm vi phải đưa về xác minh, không tự thu lại cũng không tự xóa nghĩa vụ.
5. **Chỉ khi thỏa thuận cho xử lý từng phần và các phần độc lập.** Phải kiểm ràng buộc giao chung, lượng và COD có thể phân bổ; nguồn nhận được kết quả từng dòng cùng phần chờ. Nếu toàn bộ các dòng thuộc một bộ bắt buộc đi chung hoặc tiền chưa phân giải được, không tự tách để chạy trước.
6. **Mở quyết định dừng, đổi hướng hoặc hoàn đúng phạm vi.** Cần kiểm bên đang giữ, chứng từ, nhiệm vụ và quyền phê duyệt; trả kết quả thay đổi về nguồn. Kiện chỉ nhận hoàn khi có bằng chứng nhận lại, còn POD và khoản thu đã có phải giữ dấu vết, không bị xóa bởi thao tác hủy thương mại.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mã đơn nguồn có phạm vi khách/tài khoản/gian hàng và loại đối tượng đủ để tránh nối nhầm.
- [ ] Đơn nguồn, phần thực hiện, kiện, vận đơn và lần giao liên kết được nhưng không bị dùng thay nhau.
- [ ] Phản hồi nhận dữ liệu, quyết định dịch vụ và nhận hàng thực tế nêu đúng nghĩa cùng phần hàng được xác nhận.
- [ ] Cùng thông điệp gửi lại không tạo thêm vận đơn, nhiệm vụ lấy hoặc khoản COD.
- [ ] Cùng thông điệp khác nội dung tạo xung đột có chủ thể xử lý, không tự ghi đè bản được chấp nhận.
- [ ] Bảng kê có kết quả từng dòng bền vững qua đổi thứ tự, phân biệt lượng dự kiến, chấp nhận, thực nhận và chưa bàn giao.
- [ ] Đổi địa chỉ, COD hoặc phạm vi hủy có quyết định hiệu lực và phản hồi về đúng nguồn; bản cũ không khôi phục chỉ dẫn hết hiệu lực.
- [ ] Bằng chứng nhận trên thiết bị mất mạng được đối chiếu theo thời điểm sự việc; chưa xác minh thì không khẳng định hủy hoặc nhận xong.
- [ ] Giao một phần có POD và COD đúng kiện/lần giao, không kéo phần còn lại thành đã giao hoặc đã thu.
- [ ] Chênh lệch thực thu–thực nộp có hồ sơ riêng; tiền chưa thu và kiện chưa bàn giao không bị biến thành thiếu tiền hoặc mất hàng.


## 9. Ghi nhớ khi thiết kế điểm tiếp nhận đa kênh

Thành công của tiếp nhận không nằm ở việc biến mọi dòng thành một vận đơn. Kết quả cần có là một bộ liên kết giải thích được **ai yêu cầu, phần hàng nào, điều kiện nào có hiệu lực, bên nào đã xác nhận nhận giữ và kết quả nào phải trả về nguồn**.

Giữ riêng bản gửi lại, thay đổi và nhu cầu mới; giữ riêng đơn, kiện, vận đơn và lần giao; giữ riêng tiền dự kiến, thực thu và thực nộp. Nhờ đó, một mã nguồn trùng, một đề nghị hủy đến muộn hoặc một bảng kê chưa đủ hàng không biến thành lấy trùng, mất dấu kiện hay chênh lệch COD giả.

## Tài liệu tham khảo

- [Shopify — FulfillmentOrder](https://shopify.dev/docs/api/admin-graphql/latest/objects/FulfillmentOrder): tra cứu một ví dụ chính thức về đối tượng phần thực hiện đơn, dòng hàng và địa điểm được giao xử lý; dùng để đối chiếu nhu cầu phân tách đơn thương mại/phạm vi thực hiện, không áp schema này cho mọi sàn.
- [GS1 Việt Nam — Serial Shipping Container Code (SSCC)](https://gs1.gov.vn/en/standards/identify/sscc): tra cứu định danh đơn vị logistics và cách liên kết đối tượng vật lý với thông tin vận chuyển; các mã kiện trong ví dụ là mã giả định, không được trình bày như SSCC hợp chuẩn.
- [GS1 — EPCIS ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): đối chiếu trường sự kiện, địa điểm và thời điểm ghi nhận khi phân biệt dữ liệu được nhận với sự việc vận hành đã xảy ra.
- [GS1 — EPCIS Standard 2.0.1](https://ref.gs1.org/standards/epcis/2.0.1/): tra cứu định nghĩa thời điểm sự kiện và thời điểm ghi nhận để đối chiếu nhật ký nhận hàng ngoại tuyến; quy tắc chấp nhận, hủy và COD trong bài vẫn là giả định riêng của dịch vụ.
