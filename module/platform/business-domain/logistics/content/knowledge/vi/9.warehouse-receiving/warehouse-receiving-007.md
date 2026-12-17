# Xử lý nhãn không đọc được và mã hàng chưa có trong danh mục

> Nhãn hỏng là vấn đề đọc dấu nhận diện, còn mã hàng chưa có trong danh mục là vấn đề nối một sản phẩm với dữ liệu được phép sử dụng. Phải giữ được vật thể, mã gốc, bên đang giữ và phần kết luận chưa có căn cứ; in một nhãn mới hoặc tạo một mã hàng không được tự biến hàng chưa xác định thành hàng đã nhận đúng, được cấp dùng hay đã giao.

## Mục tiêu học tập

- Phân biệt lỗi dấu mang dữ liệu, xung đột danh tính kiện và thiếu ánh xạ sản phẩm để giao đúng người xử lý.
- Lập hồ sơ tạm nối vật thể, nhãn nguồn, người giữ và phần bằng chứng còn thiếu mà không tạo thêm hàng.
- Xác định điều kiện in lại nhãn hoặc phê duyệt mã theo chủ hàng, biến thể, cấp bao gói và đơn vị tính.
- Đối chiếu số vật thể, số kiện đã xác minh và lượng sản phẩm được cấp dùng tại từng mốc dữ liệu.
- Thiết kế tiêu chí nghiệm thu khi bản quét đến muộn, cùng mã xuất hiện trên hai vật thể hoặc ánh xạ đã duyệt phải sửa.

## Bối cảnh và phạm vi

Tại cửa nhập, máy quét có thể không đọc được nhãn trên một kiện, trong khi một kiện khác quét ra mã hoàn toàn rõ nhưng phần mềm không tìm thấy sản phẩm. Hai lỗi thường xuất hiện cùng thông báo “không nhận diện được”, song cần người xử lý, bằng chứng và điều kiện đóng khác nhau. Nếu nhân viên chọn tạm một mã gần giống để cho xe đi nhanh, sai lệch có thể lan sang tồn kho, chia chọn, bằng chứng giao và thu hộ.

Bài này tập trung vào phân tích nghiệp vụ nhận hàng tại kho: phân loại lỗi, xác minh danh tính, quản lý hàng chờ và nghiệm thu việc phục hồi. Các mã, mốc thời gian, số tiền và quyền phê duyệt trong tình huống đều là giả định học tập. Chúng không thay thế điều kiện dịch vụ, quy trình an toàn hoặc thẩm quyền của doanh nghiệp thực tế.

## 1. Phân biệt bốn lớp trước khi sửa một ô mã

| Lớp thông tin | Đối tượng cần nhận diện | Lỗi có thể gặp | Điều chưa được kết luận |
|---|---|---|---|
| Dấu mang dữ liệu | Nhãn giấy, vạch, mã hai chiều hoặc ký tự đọc bằng mắt | Mực nhòe, nhãn rách, vùng đọc bị che, thiết bị không đọc được loại mã | Kiện không có danh tính hoặc hàng sai loại |
| Định danh đơn vị vật lý | Kiện, thùng, đơn vị tải đang được giao nhận | Mã đọc được nhưng không có trong phạm vi dự kiến; cùng mã xuất hiện trên hai vật thể | Có thể nhận cả hai bằng cùng một mã |
| Danh mục sản phẩm | Loại hàng, biến thể, cấp bao gói và đơn vị tính của chủ hàng | Mã chủ hàng chưa được nối với sản phẩm nội bộ; danh mục chưa đồng bộ; mã đã ngừng hiệu lực | Phải tạo sản phẩm mới hoặc dùng một sản phẩm có tên giống |
| Giao dịch và kết quả | Đơn, vận đơn, lần bàn giao, lần giao, khoản thu | Mã đúng nhưng thuộc đơn khác, phiên bản cũ hoặc lần thực hiện khác | Đã nhận đúng phạm vi hay đã phát sinh kết quả giao, tiền |

**Mã kiện không phải mã sản phẩm.** Một kiện có thể chứa nhiều loại hàng hoặc nhiều lô. Một loại hàng có thể nằm trong nhiều kiện. Mã vận đơn thể hiện phạm vi dịch vụ, không thay cho định danh từng vật thể. Lần giao là một lần thực hiện với phạm vi và bằng chứng riêng, không được tạo thêm chỉ vì đã in lại nhãn.

Trong hệ thống dùng chuẩn GS1, GTIN phục vụ định danh mặt hàng thương mại, còn SSCC phục vụ đơn vị logistics. Không suy thuộc tính sản phẩm chỉ từ hình dạng hoặc các chữ số của một mã. Với mã nội bộ, doanh nghiệp vẫn phải mô tả tương đương: mã thuộc loại đối tượng nào, ai cấp, duy nhất trong phạm vi nào và có hiệu lực khi nào. Bài học không yêu cầu mọi mã minh họa phải là một mã GS1.

Ví dụ, `KH-A / CUP-BLUE` là mã sản phẩm do khách A cấp, còn `K87-3` là mã kiện chứa bốn chiếc cốc. Nếu danh mục kho thiếu ánh xạ của `CUP-BLUE`, việc nhận giữ `K87-3` có thể đã được xác nhận; điều đó chưa cho phép cấp bốn chiếc dưới mã một loại cốc khác.

## 2. Phân loại lỗi theo kết quả kiểm, không theo thông báo màn hình

Trước tiên cần giữ nguyên chuỗi đọc gốc, nguồn quét và tình trạng nhãn. Sau đó xác định lớp nào chưa đạt. Không xóa dữ liệu gốc sau khi chuẩn hóa vì số 0 đầu, dấu phân cách hoặc định danh bên cấp có thể quan trọng.

| Tình huống | Kiểm chứng cần thực hiện | Hướng xử lý phù hợp | Cổng vẫn phải chặn |
|---|---|---|---|
| Vạch không đọc, ký tự đầy đủ và có nguồn đối chiếu | Đối chiếu ký tự với chứng từ được xác nhận và chính vật thể | Nhập có kiểm soát hoặc in lại nhãn cùng danh tính theo quy trình | Không tự xác nhận nhận hàng chỉ từ lần in |
| Không đọc được cả vạch lẫn ký tự | Thu thập chứng từ nguồn, dấu liên kết và xác nhận đúng phạm vi | Tạo hồ sơ vật thể chờ xác minh; chưa chọn mã cuối | Xuất/chia chọn theo danh tính chưa được chứng minh |
| Quét rõ nhưng không tìm thấy kiện | Kiểm bên cấp, loại mã, đơn vị chứa, phiên bản danh sách và hiệu lực | Phân giải hoặc mở ngoại lệ ngoài phạm vi | Nhận vào một vận đơn dựa trên tên người nhận giống nhau |
| Một mã xuất hiện trên hai kiện trước mặt | Ghi nhận riêng hai vật thể, kiểm lịch sử in/dán và bằng chứng nguồn | Chờ xử lý xung đột; không gộp hai vật thể thành một | Đếm cả hai bằng một danh tính hoặc tự tăng số lượng của mã |
| Mã sản phẩm quét rõ nhưng chưa có trong danh mục kho | Kiểm chủ hàng, biến thể, cấp bao gói, trạng thái danh mục và ánh xạ | Đề nghị bổ sung hoặc phê duyệt ánh xạ có căn cứ | Cấp dùng/xuất như sản phẩm đã xác định đầy đủ |
| Mã đã có nhưng thông tin hàng không khớp | Đối chiếu dữ kiện cụ thể và phạm vi kiểm được phép | Hồ sơ mâu thuẫn sản phẩm, không phải lỗi “thiếu mã” đơn thuần | Tự tạo bản sao mã để né mâu thuẫn |
| Nhiều thiết bị không tìm thấy dữ liệu mới | Kiểm phiên bản dữ liệu tại thời điểm thao tác, trạng thái kết nối | Đồng bộ/kiểm chứng danh mục và thử lại có kiểm soát | Tạo mới hàng loạt chỉ vì bộ nhớ thiết bị cũ |

Một phép kiểm chữ số hoặc định dạng chỉ trả lời mã có cấu trúc hợp lệ hay không. Nó không chứng minh nhãn được dán đúng kiện, chủ hàng đã cho phép nhập hoặc sản phẩm thực tế đúng với mô tả.

Nếu hàng chưa rõ hoặc có dấu hiệu không an toàn, dừng luồng thường và chuyển người chuyên trách theo quy trình. Không mở, thử hoặc xử lý vật liệu để tự đoán loại hàng. Việc nhận giữ tạm, từ chối dịch vụ hay bàn giao trả vẫn phải có người chịu trách nhiệm và bằng chứng tương ứng.

## 3. Hồ sơ ngoại lệ phải nối được vật thể với câu hỏi cần giải

Hàng chờ cần được kiểm soát ngay cả khi chưa có mã cuối cùng. “Không biết mã” không đồng nghĩa “không ai giữ hàng”. Một mã hồ sơ tạm giúp tìm đúng vật thể trong nội bộ nhưng không thay định danh khách hàng hoặc tự cấp quyền cho hàng đi tiếp.

### 3.1. Bộ dữ liệu tối thiểu cho nhãn không đọc được

| Nhóm | Thông tin cần ghi | Vì sao cần |
|---|---|---|
| Vật thể | Mã hồ sơ tạm duy nhất, mô tả bên ngoài đủ phân biệt trong phạm vi đang giữ, số vật thể thực tế | Ngăn hai kiện cùng bị ghi là “kiện không mã” |
| Nhãn nguồn | Ảnh/tệp chứng cứ, phần ký tự đọc được, loại mã nếu xác định được, tình trạng nhãn | Giữ căn cứ trước khi in lại hoặc sửa kết luận |
| Bàn giao | Bên giao, bên giữ, địa điểm thực tế, lần bàn giao, phạm vi xác nhận | Biết ai phải bảo quản và cung cấp thông tin |
| Thời gian | Thời điểm quan sát, tiếp nhận dữ liệu, xác minh và phê duyệt | Xử lý dữ liệu đến muộn mà không sửa lại sự việc |
| Nguồn đối chiếu | Chứng từ và phiên bản, bên cung cấp, vật thể/niêm phong liên quan, điều chưa khớp | Không dùng một tệp danh sách chung để khẳng định tùy tiện |
| Quyết định | Người xử lý, hạn kiểm tra/chuyển cấp, thao tác được phép, lý do chưa giải phóng | Không để hàng chờ vô chủ hoặc mặc định đã nhận đầy đủ |
| Kết quả phục hồi | Mã được xác nhận, căn cứ nối tạm–chính thức, người duyệt, lịch sử nhãn | Truy được từ mã mới đang quét về vật thể ban đầu |

Ghi chú vị trí cần đủ để người có quyền tìm lại kiện trong khu đang giữ. Có ảnh vị trí không chứng minh hàng vẫn còn ở đó sau một lần bàn giao khác; mỗi lần đổi người giữ hoặc đổi vị trí cần có dấu vết riêng theo quy trình.

### 3.2. Bộ dữ liệu cho mã sản phẩm chưa có

Hồ sơ này phải xác định **chủ hàng và danh mục đang xét**, không chỉ ghi một chuỗi mã. Cần có mã nguồn nguyên vẹn, tên/biến thể được chủ hàng xác nhận, cấp bao gói, đơn vị tính và hệ số chuyển đổi nếu có, yêu cầu lô/sê ri, chứng từ nguồn và phiên bản đề nghị. Đồng thời ghi rõ đang có bao nhiêu đơn vị được quan sát, bao nhiêu đã kiểm, bao nhiêu được chấp nhận và phần nào chưa xác định.

Ví dụ `CUP-BLUE` có thể là một chiếc hoặc một hộp sáu chiếc tùy danh mục nguồn. Nếu người nhập chọn “hộp” nhưng chứng từ ghi “chiếc”, số lượng tồn có thể lệch sáu lần dù mã đọc đúng. Không dùng việc tổng khối lượng gần giống để tự suy ra đơn vị tính.

Người làm danh mục và người xác nhận hàng thực nhận có trách nhiệm khác nhau. Phê duyệt mã sản phẩm không chứng minh kiện đã được kiểm đếm; xác nhận kiểm bốn vật thể không chứng minh đó là bốn đơn vị của đúng sản phẩm đã được duyệt. Các kết quả cần liên kết, không thay thế nhau.

## 4. Luồng xử lý từ cửa nhận đến giải phóng có căn cứ

```mermaid
flowchart TD
    A["Quan sát kiện và đọc nhãn nguồn"] --> B["Lưu dữ kiện gốc, người giữ và phạm vi bàn giao"]
    B --> C{"Xác định đúng đơn vị vật lý?"}
    C -->|Chưa| D["Hồ sơ tạm, vị trí chờ và người xác minh"]
    D --> E["Đối chiếu chứng từ nguồn và bằng chứng vật thể"]
    E --> C
    C -->|Có| F["Chốt liên kết danh tính và phạm vi nhận"]
    F --> G{"Cần quản lý nội dung sản phẩm?"}
    G -->|Không| H["Kiểm điều kiện chuyển tiếp đúng kiện"]
    G -->|Có| I["Đối chiếu mã, chủ hàng, đơn vị và danh mục"]
    I --> J{"Ánh xạ và điều kiện kiểm đã đủ?"}
    J -->|Chưa| K["Giữ phần hàng chờ, giao chủ danh mục xử lý"]
    K --> I
    J -->|Đủ| L["Phê duyệt kết quả và kiểm phần hàng thực tế"]
    H --> M["Giải phóng đúng phạm vi, lưu lịch sử"]
    L --> M
```

Sơ đồ không bắt buộc mọi hàng đều được mở để kiểm sản phẩm. Kiện chuyển tiếp có thể chỉ được nhận giữ nguyên kiện trong phạm vi dịch vụ; kho không tự chuyển nó thành hàng tồn theo SKU. Nếu quy trình yêu cầu quản lý nội dung sản phẩm, chỉ phần đủ bằng chứng mới đi qua cổng tương ứng.

Quy tắc “chờ” cần nêu rõ đang chờ **danh tính kiện**, **ánh xạ sản phẩm**, **kết quả kiểm**, **quyết định nhận dịch vụ** hay **vị trí/điều kiện cấp dùng**. Đã giải một lỗi không tự đóng các lỗi còn lại. Một kiện có thể được xác định danh tính nhưng nội dung vẫn bị khóa; một dòng sản phẩm đã được duyệt có thể vẫn chưa được kho thực nhận.

## 5. Phục hồi nhãn mà không làm mất danh tính hoặc tạo hàng mới

Nếu chỉ bản in bị hỏng và đã có đủ căn cứ xác nhận cùng một đơn vị vật lý, việc in lại phục hồi dấu mang dữ liệu. Cần lưu người yêu cầu, lý do, căn cứ chọn mã, số lần in, người đối chiếu sau dán và kết quả đọc lại. Số lần in không phải số kiện, còn đọc lại thành công không thay kết quả bàn giao.

Nếu cần dùng mã nội bộ mới vì quy trình quản lý nhãn của đối tác không cho dùng lại dấu cũ, phải giữ một quan hệ có hiệu lực giữa mã nguồn và danh tính vật thể đã xác nhận. Không gọi thao tác đó là “tạo kiện mới” khi cấu trúc hàng không thay đổi. Cũng không dùng quan hệ một–một nếu chưa loại trừ được hai vật thể cùng mang mã.

Các tình huống tách kiện, gộp kiện hoặc thay đổi đơn vị tải là nghiệp vụ khác. Khi vật thể mới thực sự được tạo ra, phải giữ quan hệ nguồn–đích cùng lượng hàng và nghĩa vụ liên quan. Không tái sử dụng nhãn của một kiện đã giao để đặt lên một vật thể mới nhằm làm phần mềm chấp nhận.

### Điều kiện nghiệm thu một lần in lại

- Mã được chọn có căn cứ từ nguồn đã xác minh; phần ký tự bị mất không được đoán bằng cách tăng/giảm số.
- Vật thể trước và sau dán là cùng đơn vị được chứng minh; số vật thể không đổi.
- Nhãn mới đọc được trong quy trình kiểm đã quy định và gắn đúng đối tượng.
- Mã nguồn, ảnh trước, lần in, quyết định và kết quả sau dán nối được trong lịch sử.
- Dấu nhận diện cũ được xử lý theo quy trình để không gây đọc nhầm, đồng thời chứng cứ cũ được bảo toàn.
- Không phát sinh lần nhận, vận đơn, lần giao hoặc khoản COD thứ hai từ cùng sự việc.

Không cần công bố chi tiết ảnh nhãn hay thông tin liên hệ cho mọi người xem báo cáo. Người phân tích phải xác định ai được xem dữ kiện nhận diện và ai chỉ cần biết mã hồ sơ, phạm vi bị chặn và bước xử lý tiếp theo.

## 6. Bổ sung mã hàng: quyết định danh mục và quyết định nhận là hai cổng

Có ba kết quả chính khi mã nguồn chưa được tìm thấy:

1. **Sản phẩm đã có, thiếu ánh xạ đúng chủ hàng.** Bổ sung quan hệ từ mã nguồn sang sản phẩm hiện hữu sau khi đối chiếu biến thể, cấp bao gói, đơn vị tính và hiệu lực. Không tạo thêm sản phẩm chỉ để giải một chuỗi mã khác.
2. **Sản phẩm mới thật sự trong danh mục đang quản lý.** Người có quyền xác nhận bộ thuộc tính và phê duyệt bản ghi mới theo chính sách. Nhân viên cửa nhận không tự cấp GTIN; mã nội bộ của kho và mã do chủ hàng/đơn vị có thẩm quyền cấp phải được phân biệt.
3. **Chưa đủ căn cứ hoặc có mâu thuẫn.** Giữ phần hàng ở trạng thái chờ phù hợp, yêu cầu dữ kiện cụ thể. Không ánh xạ sang “hàng khác”, “tạp hóa” hoặc mã gần giống để xuất cho kịp chuyến.

Một mã nguồn có thể trùng chuỗi giữa hai khách. Vì vậy yêu cầu cần xác định phạm vi: chẳng hạn `(chủ hàng, mã nguồn, cấp bao gói, phiên bản hiệu lực)`. Đây là cách diễn đạt nghiệp vụ, không phải bắt buộc triển khai một khóa cơ sở dữ liệu cụ thể. Với cùng phạm vi đã xác định, không được có hai đích cùng được chọn tự động.

### Ví dụ quyết định ánh xạ

| Dữ kiện đã xác minh | Quyết định | Điều phải giữ lại |
|---|---|---|
| Khách A dùng `NOTE-10` cho một quyển vở xanh; danh mục đã có đúng quyển và đơn vị | Thêm ánh xạ có duyệt | Chuỗi nguồn, đích, cấp bao gói, người duyệt và hiệu lực |
| Khách B cũng dùng `NOTE-10` nhưng chỉ một thùng mười quyển | Không tái dùng ánh xạ của A | Chủ hàng và hệ số đơn vị được xác nhận riêng |
| `CUP-BLUE` là cốc xanh; kho chỉ có cốc đỏ cùng dung tích | Đề nghị sản phẩm mới hoặc chờ chứng minh đúng biến thể | Không hợp nhất chỉ vì tên chung là “cốc” |
| Thiết bị không có mã nhưng danh mục kho đã duyệt từ trước | Xử lý phiên bản dữ liệu, không tạo sản phẩm trùng | Mốc duyệt nguồn và phiên bản thiết bị đã dùng |
| Đề nghị mã mới không nêu đơn vị và cấp bao gói | Chưa phê duyệt | Chủ yêu cầu, thông tin còn thiếu, hạn phản hồi và phần hàng bị chặn |

Sau khi danh mục được phê duyệt, cần đánh giá lại đúng các dòng đang chờ. Chỉ dòng khớp với phạm vi được duyệt mới được giải phóng. Nếu bài toán còn yêu cầu kiểm lô, sê ri, chất lượng hoặc đưa vào vị trí đã xác nhận, các cổng đó vẫn phải hoàn tất trước khi lượng được cấp dùng.

## 7. Thiết bị ngoại tuyến, quét trùng và sửa kết luận

Lưu riêng thời điểm sự việc, thời điểm hệ thống nhận dữ liệu và mốc chấp nhận kết luận. Bản ghi “không tìm thấy mã” xảy ra lúc 08:05 có thể tải lên lúc 10:20, sau khi danh tính đã được giải lúc 09:10. Nó vẫn hữu ích để giải thích lịch sử, nhưng không tự đưa kiện đã xác minh trở về chưa xác định.

Đối với nhãn và danh mục, cần kiểm tối thiểu các tình huống sau:

| Tình huống | Kết quả nghiệp vụ cần đạt |
|---|---|
| Cùng sự kiện quét được gửi lại ba lần | Giữ dấu gửi lại khi cần tra soát; không tăng số vật thể hoặc số lần nhận |
| Yêu cầu bổ sung mã được gửi lại sau mất phản hồi | Trả/truy kết quả của đúng đề nghị; không tạo hai sản phẩm cùng phạm vi |
| Hai người chọn hai đích khác nhau cho cùng hồ sơ tạm | Chặn giải phóng đến khi người có quyền xử lý xung đột; không chọn bản tin tới sau |
| Có quyết định mới nhưng thiết bị vẫn dùng bản danh mục cũ | Ghi rõ căn cứ thao tác; xác minh và xử lý phần bị ảnh hưởng theo quyền, không sửa giờ sự việc |
| Mã tạm đã liên kết với mã chính, bản quét tạm đến muộn | Phân giải theo liên kết đã duyệt và thời điểm; không tạo thêm một kiện chưa xác định |
| Sau nhập kho phát hiện ánh xạ sản phẩm sai biến thể | Mở hồ sơ sửa, xác định lượng/vị trí/đơn đã bị ảnh hưởng; khóa đúng phần cần xác minh, không xóa lịch sử |
| Nhãn phục hồi đã được đưa vào một POD | Giữ liên kết để truy về kiện gốc; sửa nhãn không tự làm POD hợp lệ hay không hợp lệ |

Không dùng việc sửa liên kết để xóa một khoản tiền đã thực thu. Nếu khoản thu bị gắn nhầm kiện, cần quyết định sửa phân bổ và kiểm số tiền theo chứng từ; tiền quỹ thực nhận vẫn là sự việc riêng. Bài học dừng ở yêu cầu nghiệp vụ và tiêu chí quan sát, không triển khai API hoặc thuật toán xử lý bản tin.

## 8. Ví dụ hoàn chỉnh: một nhãn hỏng, một mã sản phẩm mới và kiện ngoài phạm vi

### 8.1. Dữ kiện đầu vào và chính sách đã chốt

Kho `WH-87` nhận lô `LH-87` lúc sáng ngày D. Bảng kê `BK-87/v1` có năm kiện; mã dưới đây là mã nội bộ giả định, không phải GTIN hoặc SSCC mẫu.

| Kiện dự kiến | Mục đích nhận | Nội dung/quy tắc xác nhận | Vấn đề tại cửa nhận |
|---|---|---|---|
| `K87-1` | Hàng lưu kho của khách A | 10 quyển vở `NOTE-G`, đơn vị quyển | Nhãn đọc được, ánh xạ `A / NOTE-G` đã có |
| `K87-2` | Hàng lưu kho của khách A | 8 quyển vở `NOTE-G`, đơn vị quyển | Vạch nhòe, hai ký tự cuối mất; chưa đủ căn cứ chọn mã |
| `K87-3` | Hàng lưu kho của khách A | 4 cốc nhựa thông thường `CUP-BLUE`, đơn vị chiếc | Mã kiện đọc được, mã sản phẩm chưa có ánh xạ |
| `K87-4` | Kiện nguyên niêm phong để chuyển tiếp | Vận đơn `VD87-T`; COD được phân bổ 300.000 đồng | Danh tính và điều kiện nhận giữ đã đủ |
| `K87-5` | Kiện nguyên niêm phong để chuyển tiếp | Cùng vận đơn; COD được phân bổ 200.000 đồng | Danh tính và điều kiện nhận giữ đã đủ |

Ba kiện lưu kho không thuộc vận đơn chuyển tiếp `VD87-T` và không nằm trong tổng COD của ví dụ. Phí dịch vụ do chủ hàng thanh toán riêng. Chuyển tiếp cho phép giao tách theo từng kiện, mỗi kết quả giao có lần thực hiện và POD tương ứng.

Chính sách giả định cho phép kho nhận giữ tạm một vật thể chưa xác định với biên bản có bên giao và bên nhận, nhưng không ghi đã nhận đủ một mã dự kiến khi chưa đối chiếu. Vật thể tạm đặt ở vị trí chờ riêng, không được cấp dùng hoặc xuất tuyến. Việc mở kiểm ba kiện lưu kho được chủ hàng cho phép; hai kiện chuyển tiếp chỉ kiểm phạm vi nguyên kiện.

Ngoài năm vật thể nói trên, người giao xuất trình một thùng thứ sáu không nằm trong danh sách và không có chứng từ đủ để nối với khách A. Kho lập hồ sơ tạm `U87-X` theo quy trình tiếp nhận chờ xác minh riêng; **không dùng thùng đó để bù cho `K87-2`**. Mục đích nhận giữ tạm không phải chấp thuận nhập vào tồn khách A hoặc nhận dịch vụ vận chuyển mới.

### 8.2. Nhật ký và quyết định theo căn cứ

| Mốc sự việc | Dữ kiện | Quyết định được phép | Điều không được làm |
|---|---|---|---|
| 08:05 | Vật thể nhãn hỏng được đánh hồ sơ `U87-2`; lưu ảnh, bên giao, vị trí `CHO-02` | Nhận giữ tạm đúng một vật thể, mở câu hỏi danh tính | Đoán phần ký tự còn mất để ghi ngay `K87-2` |
| 08:20 | Hai bên chốt nhận theo danh tính `K87-1`, `K87-3`, `K87-4`, `K87-5` | Ghi bốn kiện đã xác định; lưu bảo lưu nội dung sản phẩm ở `K87-3` | Gọi toàn bộ năm kiện dự kiến đã xác minh đủ |
| 08:25 | Thùng ngoài phạm vi có hồ sơ `U87-X`, khu chờ khác | Ghi một vật thể giữ tạm ngoài bảng kê, giao người xác minh nguồn | Tạo một kiện mới dưới khách A hoặc cho vào vận đơn T |
| 08:40 | Mở kiểm được phép: `K87-1` có 10 quyển; `K87-3` có 4 cốc xanh, chủ hàng chưa duyệt ánh xạ | Ghi lượng quan sát/kiểm và phần chờ mã sản phẩm | Ghi bốn cốc dưới mã cốc đỏ đã có |
| 09:10 | Chủ nguồn cung cấp ảnh trước giao gắn đặc điểm kiện với mã đầy đủ, bản kê gốc và xác nhận của bên giao; người có quyền đối chiếu đạt | Chốt `U87-2` là cùng vật thể `K87-2`; giữ quan hệ hồ sơ và lịch sử từ 08:05 | Xóa hồ sơ tạm rồi tạo thêm một dòng nhận thứ hai |
| 09:20 | Nhãn `K87-2` được in lại, dán/đọc đối chiếu; mở kiểm đủ 8 quyển `NOTE-G` | Xác nhận kết quả nhận theo danh tính và lượng kiểm tại mốc thật | Lấy thời điểm in để ghi đã nhận vật lý mới lần nữa |
| 10:00 | Chủ danh mục duyệt `A / CUP-BLUE`, đơn vị chiếc, sang sản phẩm cốc xanh mới `CUP-B02`; xác nhận không phải cốc đỏ `CUP-R01` | Giải điều kiện thiếu ánh xạ cho đúng bốn cốc trong `K87-3` sau kiểm khớp | Áp quan hệ đó cho mọi khách cũng có chuỗi `CUP-BLUE` |
| 10:20 | Thiết bị gửi lại bản ghi 08:05 hai lần: “chưa xác định”, tham chiếu `U87-2` | Lưu nguồn/lần gửi lại, phân giải về hồ sơ đã chốt; không hạ kết luận hiện tại | Tạo lại vật thể chờ hoặc cộng hai lần nhận |
| 10:30 và 11:00 | Quy trình vị trí/cấp dùng xác nhận lần lượt 18 quyển `NOTE-G`, rồi 4 cốc `CUP-B02` | Chỉ lượng đã qua cổng cấp dùng tương ứng mới khả dụng | Coi mốc duyệt mã 10:00 là đủ để bỏ qua vị trí và kiểm hàng |
| 11:15 | Chủ nguồn của `U87-X` chưa đủ căn cứ, việc xác minh được chuyển cấp theo hạn | Giữ một hồ sơ tạm ngoài phạm vi với người giữ/người xử lý cụ thể | Gọi lô của A bị thừa một kiện hoặc tự đưa vào tồn |

Ảnh và xác nhận ở 09:10 chỉ là bộ căn cứ giả định được chính sách ví dụ chấp nhận. Trong thực tế không mặc định một bức ảnh hoặc lời xác nhận đơn phương luôn đủ. Khi hai vật thể có đặc điểm giống nhau hoặc chứng cứ mâu thuẫn, tiếp tục trạng thái chờ và yêu cầu căn cứ bổ sung thay vì chọn cho tiện.

### 8.3. Sản phẩm đầu ra: bảng kiểm đếm và trạng thái bị chặn

Tại 08:30, kho đang giữ **sáu vật thể**: bốn có danh tính đã chốt theo bảng kê, một tạm `U87-2` chờ xác minh có liên quan đến phạm vi dự kiến, một tạm `U87-X` ngoài phạm vi. Không viết “bốn nhận + hai thiếu” vì số vật thể thực có và số mã dự kiến được xác nhận là hai đại lượng khác nhau.

Sau 09:20, danh tính của cả năm kiện dự kiến được xác nhận: `K87-1` đến `K87-5`. `U87-2` và `K87-2` là **một vật thể**, không phải hai kiện. `U87-X` vẫn là một vật thể ngoài phạm vi. Vì vậy tổng vật thể giữ là `5 + 1 = 6`; tổng nhận đúng danh tính trong bảng kê là 5, không phải 6 hoặc 7.

| Phần hàng/hồ sơ | Kết quả sau 11:00 | Phần chưa được suy ra |
|---|---|---|
| `K87-1` + `K87-2` | 18 quyển `NOTE-G` kiểm khớp, đã qua cổng cấp dùng của ví dụ | Không tự tổng hợp với cốc thành một lượng cùng mã |
| `K87-3` | 4 chiếc cốc xanh `CUP-B02`, ánh xạ có duyệt, đã qua kiểm và cổng cấp dùng | Không phải 4 hộp; không có tồn cốc đỏ từ lô này |
| `K87-4`, `K87-5` | Hai kiện đã nhận giữ để chuyển tiếp, chưa có kết quả giao cuối tại 11:00 | Không cộng vào tồn sản phẩm được bán của kho |
| `U87-2` | Hồ sơ tạm đã giải danh tính, liên kết với `K87-2`; còn tra cứu được | Không cộng riêng vào số kiện hiện có |
| `U87-X` | Một vật thể giữ tạm riêng, chưa nối chủ hàng/dịch vụ, có việc chuyển cấp | Không vào mẫu số năm kiện của A hay vận đơn T |

Ba đầu ra cần lưu gồm: hồ sơ nhãn hỏng có quan hệ tạm–chính thức; quyết định danh mục `A / CUP-BLUE → CUP-B02`; bảng nhận theo phạm vi và phần chưa giải. Mỗi đầu ra có căn cứ, người duyệt và thời điểm riêng, đủ để giải thích vì sao có thể hết lỗi nhãn nhưng vẫn còn hàng chờ khác.

### 8.4. Theo dõi tiếp đến POD và bảng kê COD

Trong cùng tình huống, `K87-4` được giao trong lần `LG87-41`, POD hợp lệ, thu 300.000 đồng. `K87-5` có lần `LG87-51` không giao được do người nhận vắng; chưa thu tiền. Ngày D+1, lần `LG87-52` giao `K87-5`, POD hợp lệ và thu 200.000 đồng. Tổng thực thu hợp lệ là **500.000 đồng**.

Bảng kê nguồn có ba dòng: `PT87-4` 300.000, bản gửi lại đúng `PT87-4` 300.000 và `PT87-5` 200.000. Tổng cộng thô là **800.000 đồng**, nhưng dòng gửi lại không là khoản thu thứ hai; sau đối chiếu đúng phạm vi chỉ còn **500.000 đồng**. Quỹ nhận 490.000 đồng, tạo chênh nộp **10.000 đồng** cần chủ thể xử lý. Chưa có dữ kiện về chuyển tiền cho chủ hàng.

Việc giải nhãn `K87-2` và mã cốc `K87-3` không thay đổi COD của hai kiện chuyển tiếp. Không lấy giá trị 18 quyển vở, bốn cốc hoặc thùng `U87-X` cộng vào tiền thu hộ. Cũng không xóa POD của `K87-4` để làm số tiền trên bảng kê khớp quỹ.

### 8.5. Vì sao thiết kế như vậy và nhánh ngoại lệ độc lập

1. **Tách danh tính với dấu mang dữ liệu:** giữ cùng vật thể `K87-2` qua nhãn hỏng, hồ sơ tạm và nhãn in lại. Điều này ngăn số lần in hoặc lần đồng bộ biến thành số kiện nhận.
2. **Tách danh tính kiện với danh mục sản phẩm:** `K87-3` được nhận giữ có bảo lưu nhưng bốn cốc chưa được cấp dùng khi thiếu mã phù hợp. Điều này tránh vừa mất dấu hàng tại kho vừa ghi tồn sai biến thể.
3. **Tách bộ đếm theo phạm vi:** năm kiện dự kiến, sáu vật thể giữ và hai kiện chuyển tiếp là ba tập khác nhau. Thùng ngoài bảng kê không bù cho kiện nhãn hỏng và không tự sinh nghĩa vụ cho khách A.
4. **Tách thời điểm nghiệp vụ với dữ liệu đến:** bản quét cũ vẫn được giữ để giải thích lịch sử nhưng không phá kết luận đã xác minh hoặc tạo thu/nhận trùng.

**Nhánh độc lập, không cộng vào diễn biến chính:** nếu tại 09:10 xuất hiện một kiện thứ hai có cùng nhãn `K87-2`, bộ căn cứ một–một không còn đủ. Kho giữ riêng hai vật thể, mở xung đột định danh và không giải phóng cả hai dưới cùng mã. Có thể tiếp tục phần `K87-1`, `K87-3`, `K87-4`, `K87-5` nếu quyền, mức kiểm và chính sách cho phép; riêng hai vật thể xung đột phải có quyết định và người xử lý. Không tự cấp một nhãn mới cho vật thể thứ hai để che mất nguyên nhân trùng.

## 9. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

Các yêu cầu nên diễn đạt thành điều kiện và kết quả quan sát được, không chỉ thành danh sách màn hình cần có.

| Mã | Điều kiện thử | Kết quả đạt |
|---|---|---|
| NT-01 | Một vật thể không đọc được cả mã và ký tự | Có hồ sơ tạm, nguồn chứng cứ, vị trí/người giữ, câu hỏi xác minh và cổng bị chặn; không tự chọn mã dự kiến |
| NT-02 | Nhãn được in lại cho vật thể đã xác định | Đếm một vật thể; truy được ảnh gốc, mã nguồn, lý do và kết quả đọc sau dán |
| NT-03 | Cùng mã đọc được trên hai vật thể | Có hai hồ sơ vật thể/xung đột; không tự xuất cả hai bằng một danh tính |
| NT-04 | Mã nguồn có ở khách B nhưng thiếu ở khách A | Không tự áp ánh xạ của B; yêu cầu được kiểm theo đúng chủ hàng |
| NT-05 | Một mã sản phẩm mới thiếu đơn vị tính | Giữ chờ phê duyệt; không tạo lượng khả dụng theo đơn vị đoán |
| NT-06 | Phê duyệt danh mục xong nhưng chưa kiểm hàng/đưa vào vị trí theo quy tắc | Chỉ mở điều kiện danh mục; lượng cấp dùng vẫn theo các cổng còn thiếu |
| NT-07 | Bản quét tạm cũ đến sau khi danh tính đã chốt | Giữ lịch sử, không tạo vật thể mới hoặc làm lùi kết luận hiện tại |
| NT-08 | Gửi lại cùng đề nghị tạo mã sau mất phản hồi | Truy được đúng một kết quả nghiệp vụ, không tạo sản phẩm hoặc ánh xạ trùng |
| NT-09 | Bảng kê có vật thể ngoài phạm vi | Ghi nhận riêng và giao chủ xử lý; không cộng vào số kiện đã nhận của vận đơn đang xét |
| NT-10 | Sau phê duyệt phát hiện ánh xạ sai | Giữ bản gốc và quyết định sửa, xác định phạm vi ảnh hưởng tồn/vị trí/đơn; không xóa dấu vết |
| NT-11 | Hai kiện của vận đơn giao ở hai lần khác nhau | POD và khoản thu khớp từng kiện/lần; giao một kiện không đóng kiện còn lại |
| NT-12 | Khoản thu gửi lại hoặc quỹ nộp thiếu | Không thu trùng; có chênh lệch đúng số và đúng chủ thể, không sửa giá trị hàng để làm cân |

Cần kiểm cả quyền của người quyết định. Một thao tác có đủ dữ liệu nhưng người thực hiện không được quyền phê duyệt ánh xạ hoặc nhận giữ thì chưa đủ điều kiện đạt. Quyền nên có phạm vi và hiệu lực, nhất là khi hàng được chuyển giữa ca hoặc thiết bị đang ngoại tuyến.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đoán ký tự nhãn mất dựa vào thứ tự trên bảng kê | Nhận nhầm kiện, bù giả kiện thiếu hoặc đẩy nhầm tuyến | Giữ vật thể bằng hồ sơ tạm và yêu cầu căn cứ nối đúng danh tính; không dùng số thứ tự làm bằng chứng |
| In một mã mới rồi xóa ảnh nhãn cũ | Không truy được lịch sử hoặc lý do đổi nhận diện | Lưu chứng cứ trước, quyết định và quan hệ mã; đối chiếu vật thể sau dán, không đếm lần in |
| Chọn SKU có tên gần giống khi mã chưa có | Tồn sai biến thể/đơn vị, xuất nhầm khách | Kiểm chủ hàng, cấp bao gói, đơn vị và thuộc tính; phê duyệt ánh xạ hoặc bản ghi mới đúng quyền |
| Dùng cùng ánh xạ cho mọi khách có chuỗi mã giống | Một mã nguồn kéo hàng của hai chủ sang cùng kết quả | Phạm vi hóa quan hệ và hiệu lực; báo xung đột khi chưa có một đích xác định |
| Gọi mọi hàng chờ mã là chưa được kho giữ | Mất đầu mối bảo quản và thời gian bàn giao | Ghi nhận giữ thực tế và cổng đang chặn riêng; biên bản bảo lưu không bị mất khi lỗi danh mục còn mở |
| Tạo “hàng khác” để nhập tạm vào lượng bán được | Hàng chưa rõ có thể bị cấp dùng trước khi xác minh | Dùng hồ sơ chờ có vị trí và quyền giải phóng; không thay mã sản phẩm chưa rõ bằng một mã bán được |
| Áp bản quét đến sau làm trạng thái mới nhất | Kiện đã xác minh quay lại chờ, nhận hoặc thu bị cộng trùng | Kiểm thời điểm sự việc, liên kết tạm–chính thức và phạm vi quyết định; giữ lịch sử bản gửi lại |
| Sửa nhãn hoặc mã hàng rồi tự đóng hồ sơ COD | Tiền nộp thiếu bị che hoặc một giao dịch thu được tạo lại | Đối chiếu POD/khoản thu/bảng kê theo nghĩa vụ riêng; thay nhận diện không sửa được sự việc tiền |

## Bài thực hành

### Bài 1 — Vạch hỏng nhưng phần ký tự còn đầy đủ

Kho nhận hai kiện `P11`, `P12` theo bảng kê v2. Vạch của `P12` nhòe, dòng ký tự đầy đủ còn đọc được. Người giao xuất trình chứng từ v2 có hai mã này; quy trình giả định cho phép người có quyền đối chiếu vật thể và ký tự trước khi in lại. Nhân viên đã in một lần lỗi và một lần đạt cho `P12`; chỉ có hai vật thể thực tế.

Hãy lập bảng kết quả theo từng kiện gồm danh tính, số vật thể, số lần in, bằng chứng cần lưu và điều kiện xác nhận nhận. Nêu hai kết luận không được suy từ việc nhãn mới đọc được.

### Bài 2 — Mã nguồn giống nhưng chủ hàng và cấp bao gói khác

Danh mục hiện có `A / PACK-6 → SP-01`, đơn vị hộp sáu chiếc. Lô mới của khách B có nhãn sản phẩm `PACK-6`, chứng từ ghi 12 **chiếc**, trong hai kiện `PB1`, `PB2`. B xác nhận mã đó là loại hàng khác, đơn vị chiếc; chưa cung cấp đủ biến thể. Hai bên đã xác nhận kho giữ hai kiện với bảo lưu chờ danh mục, chưa cho cấp dùng.

Hãy phân loại lỗi, lập hồ sơ cần bổ sung và chọn kết quả được phép trước khi có dữ kiện biến thể. Đưa ra yêu cầu chống ánh xạ sai và cách thể hiện số lượng mà không biến 12 chiếc thành 12 hộp.

### Bài 3 — Hồ sơ tạm đã được giải nhưng dữ liệu cũ đến sau

Lúc 08:00 kho lập `U21` cho một kiện nhãn không đọc được. Lúc 09:00 người có quyền xác minh `U21` chính là `P21`, đã in lại và chốt nhận theo đúng danh tính. Lúc 09:30 máy chủ nhận ba bản gửi cùng sự kiện 08:00 của `U21`. Lúc 10:00 có báo cáo một vật thể khác mang nhãn `P21`; chưa có chứng cứ khẳng định đó là cùng vật thể hoặc bản ghi trùng. Quy trình yêu cầu giữ phần xung đột chưa xuất.

Hãy lập kết quả tại 09:30 và 10:00, phân biệt gửi lại dữ liệu với báo cáo vật thể thứ hai. Nêu hồ sơ cần giữ, việc phải chặn và hai tiêu chí nghiệm thu. Không tự suy cả hai vật thể đều thuộc một lần nhận.

### Bài 4 — Sửa ánh xạ sau khi đã nhận và giữ hàng cho đơn

Tình huống độc lập với WH-87. Khách C bàn giao một kiện P41, gồm tám cốc nhựa xanh, đơn vị chiếc. Kho đã kiểm đủ tám chiếc, xác nhận vị trí L41 và chất lượng đạt lúc 09:05. Nhân viên danh mục lại duyệt nhầm C / CUP-4 sang mã cốc đỏ R1; hệ thống ghi tám chiếc dưới mã đó. Cùng kho còn năm chiếc R1 đúng từ lô trước, có nguồn và vị trí khác.

Lúc 09:20, ba chiếc thuộc P41 được giữ cho đơn O41, chưa lấy khỏi vị trí và chưa xuất. Lúc 09:30, chủ danh mục xác nhận bằng chứng màu xanh, mở sửa sai có thẩm quyền và khóa đúng tám chiếc P41; năm chiếc đỏ lô trước không bị ảnh hưởng. Lúc 09:40, quyết định sửa được duyệt sang mã xanh B1, giữ nguyên lượng tám chiếc và lịch sử nhận. Chính sách cho phép giải phóng năm chiếc chưa phân bổ sau khi liên kết danh mục/vị trí đã được đối chiếu; ba chiếc giữ cho O41 vẫn bị chặn đến khi bộ phận đơn xác nhận lại dòng sản phẩm. Tại 09:45 việc đó chưa xong.

Kho còn giữ một vật thể U42 chưa rõ chủ hàng, không có căn cứ liên quan P41. Lúc 10:00 thiết bị gửi lại hai lần đề nghị ánh xạ sai đã phát sinh lúc 09:10; không có vật thể hoặc bằng chứng mới. Chủ hồ sơ có hạn chuyển cấp 10:30 cho việc sửa đơn và hồ sơ U42.

Hãy lập bảng tại 09:30 và 09:45 theo nguồn hàng, mã, lượng, khả năng cấp dùng và việc còn mở. Nêu cách xử lý hai bản gửi lại lúc 10:00, người xác nhận trước khi giải phóng ba chiếc và ba tiêu chí nghiệm thu. Không coi số lần sửa là số lần nhập; không cộng U42 hoặc giá trị tám cốc vào COD của ví dụ chính.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — In lại không tạo vật thể mới.** Có hai kiện thực tế. Kết quả tối thiểu theo từng kiện:

   | Kiện | Số vật thể | Lần in lại trong tình huống | Bằng chứng và điều kiện nhận |
   |---|---:|---|---|
   | P11 | 1 | Không có lần in lại phát sinh được nêu | Đối chiếu bảng kê v2, vật thể và xác nhận bàn giao đúng phạm vi |
   | P12 | 1 | Hai: một lỗi, một đạt | Ký tự nguồn còn đủ, chứng từ v2, ảnh/tình trạng nhãn gốc, người duyệt chọn mã, lịch sử hai lần in, đối chiếu sau dán và hai bên xác nhận nhận |

   P12 giữ cùng danh tính vì chỉ phục hồi nhãn của chính vật thể đã đối chiếu. Hai lần in không biến nó thành hai kiện; chưa được suy nội dung đủ, đã cấp dùng hoặc đã giao người nhận chỉ vì nhãn mới đọc được.

2. **Bài 2 — Đúng chuỗi mã chưa đúng danh mục.** Lỗi là thiếu thông tin/ánh xạ sản phẩm trong phạm vi khách B, không phải lỗi đọc mã hai kiện. Cần bổ sung biến thể, mô tả được B xác nhận, cấp bao gói, đơn vị chiếc, căn cứ nguồn và người có quyền duyệt. Trước khi đủ dữ kiện:

   | Phạm vi | Kết quả được phép | Kết quả bị chặn |
   |---|---|---|
   | PB1, PB2 | Hai kiện đã nhận giữ có bảo lưu; người giữ/vị trí vẫn rõ | Không gọi là chưa có ai nhận giữ chỉ vì thiếu danh mục |
   | Nội dung nguồn B | Ghi **12 chiếc khai báo** và kết quả kiểm thực tế riêng nếu có | Không ghi 12 hộp, không suy đã kiểm đủ 12 chiếc |
   | B / PACK-6 | Hồ sơ chờ biến thể và duyệt trong đúng phạm vi B | Không dùng ánh xạ của A hoặc cấp dùng dưới sản phẩm A |

   Chống sai bằng điều kiện chủ hàng–mã nguồn–cấp bao gói–đơn vị–hiệu lực cùng khớp. Có bản ghi của A không giải được chỗ thiếu của B vì hai mã chỉ giống chuỗi, không cùng ý nghĩa.

3. **Bài 3 — Phân biệt gửi lại với báo cáo vật thể khác.**

   | Mốc | Kết luận có căn cứ | Việc phải giữ/chặn |
   |---|---|---|
   | 09:30 | Một vật thể đã xác minh U21 → P21; ba bản gửi của sự kiện 08:00 không tăng số nhận | Giữ liên kết tạm–chính thức, nhãn gốc và dấu gửi lại; không hạ trạng thái |
   | 10:00 | Có báo cáo xung đột, chưa đủ căn cứ kết luận là bản tin trùng hoặc cùng vật thể | Giữ nguồn báo, vị trí/người giữ, chứng cứ hai phía và người xử lý; chặn xuất phần tranh chấp |

   Hai tiêu chí: gửi lại cùng sự kiện không tăng số nhận từ một lên bốn; báo cáo vật thể khác mang P21 không được giải bằng “bản mới thắng” hay in mã tùy ý. Chỉ sau xác minh có thẩm quyền mới kết luận số vật thể và danh tính, bởi nguồn thứ hai chưa được chứng minh là trùng.

4. **Bài 4 — Sửa theo nguồn, không xóa lịch sử nhận.**

   | Mốc/phần hàng | Mã đang phản ánh | Lượng và khả năng cấp dùng | Việc còn mở |
   |---|---|---|---|
   | 09:30 — P41 | R1 bị xác định gắn sai | Tám chiếc tại L41 bị khóa; ba đã giữ cho O41 và năm chưa phân bổ | Chủ danh mục duyệt mã xanh và đối chiếu nguồn/vị trí; ba giữ đơn nằm trong tám |
   | 09:30 — lô đỏ cũ | R1 đúng | Năm chiếc ngoài phạm vi lỗi, giữ điều kiện riêng | Không đổi mã/khóa lô cũ chỉ vì cùng mang R1 |
   | 09:45 — P41 | B1 theo quyết định 09:40 | Tám chiếc: năm chưa phân bổ đã được giải phóng, ba giữ đơn còn bị chặn | Bộ phận đơn xác nhận lại dòng O41 trước cấp dùng |
   | 09:45 — lô đỏ cũ | R1 đúng | Năm chiếc giữ nguyên nguồn/trạng thái | Không tạo lượng mới do sửa danh mục |
   | Cả hai mốc — U42 | Hồ sơ tạm chưa gán sản phẩm/chủ hàng | Một vật thể riêng, không vào tám cốc hoặc tồn bán được | Xác minh nguồn, người giữ/vị trí; chuyển cấp theo hạn 10:30 |

   Riêng P41 vẫn có **8 = 5 chưa phân bổ + 3 giữ đơn**, không phải 11. Sau sửa có năm chiếc đỏ nguồn cũ và tám chiếc xanh P41; không được để R1 = 13 rồi cộng thêm B1 = 8. Sửa mã không tự tạo lần nhập hoặc lần di chuyển vật lý.

   Hai bản gửi lại lúc 10:00 nối về cùng đề nghị 09:10 và lịch sử quyết định đã sửa. Không áp lại mã đỏ hoặc tạo mã xanh trùng; nếu chưa phân giải được thì có việc xác minh, không dùng thứ tự nhận để đè quyết định 09:40. Trước giải phóng ba chiếc, bộ phận đơn xác nhận O41 dùng B1 đúng yêu cầu; kho đối chiếu lượng/vị trí và người có quyền cho cấp dùng chốt kết quả. Mốc 10:30 là hạn chuyển cấp, không tự mở khóa.

   Ba tiêu chí nghiệm thu: (a) sửa ánh xạ giữ một lần nhận tám chiếc và nguyên năm chiếc đỏ cũ; (b) gửi lại đề nghị không đổi kết quả B1 hoặc tạo lượng trùng; (c) ba chiếc giữ đơn không được lấy khi xác nhận dòng đơn chưa hoàn tất, còn U42 vẫn có hồ sơ riêng. Không phát sinh COD mới; tổng 500.000 thực thu ở ví dụ chính thuộc hai kiện chuyển tiếp khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã vạch không đọc được không đồng nghĩa kiện chưa có danh tính, và vì sao đọc được mã cũng chưa đủ để nhận giữ?
2. Hai khách dùng cùng chuỗi mã sản phẩm thì cần đối chiếu những thuộc tính nào trước khi chọn ánh xạ?
3. Mã hồ sơ tạm giải quyết việc gì và chưa cấp được quyền gì cho hàng đang chờ?
4. Trong ví dụ chính, vì sao sáu vật thể giữ, năm kiện xác minh và 18 quyển vở không phải ba cách đếm thay thế nhau?
5. Nếu đã duyệt ánh xạ nhưng chưa hoàn tất kiểm hàng và vị trí cấp dùng, được phép thay đổi kết luận nào?
6. Tại sao bản tin “chưa xác định” đến muộn không tự hạ trạng thái, còn báo cáo vật thể khác cùng mã lại cần xác minh riêng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Nhãn là dấu mang dữ liệu; danh tính có thể còn được xác minh từ ký tự, chứng từ và vật thể. Ngược lại, mã đọc rõ chỉ giúp tìm hồ sơ, không chứng minh nhãn đúng kiện và hai bên đã chấp nhận bàn giao đúng phạm vi.
2. Kiểm chủ hàng/bên cấp, loại và biến thể sản phẩm, cấp bao gói, đơn vị/hệ số, phiên bản và hiệu lực. Hộp sáu chiếc của A không thành một chiếc của B chỉ vì màn hình tìm thấy chuỗi giống nhau.
3. Hồ sơ tạm nối vật thể thực với chứng cứ, vị trí/người giữ và câu hỏi xác minh. Nó không tự là mã sản phẩm, không chấp thuận dịch vụ cuối cùng và không cho xuất/cấp dùng phần hàng chưa rõ.
4. Sáu là tổng vật thể gồm U87-X; năm là kiện của bảng kê đã xác minh; 18 quyển là lượng một sản phẩm trong hai kiện lưu kho. Khác đơn vị/mẫu số nên không thay nhau; U87-2 không được cộng thêm khi đã nối về K87-2.
5. Chỉ kết luận điều kiện danh mục đã giải cho đúng phạm vi duyệt. Kiểm, nhận giữ và cấp dùng cần căn cứ riêng; bốn cốc không thành khả dụng chỉ nhờ ánh xạ lúc 10:00.
6. Bản tin muộn đã biết là sự việc cũ cần đặt đúng lịch sử, không phải quan sát hiện tại mới. Báo cáo vật thể khác tạo khả năng xung đột chưa loại trừ nên cần xác minh và giữ đúng phần bị chặn, không mặc định là gửi lại.

</details>

## Checklist nghiệm thu

- [ ] Lỗi được phân vào nhãn, danh tính kiện, danh mục sản phẩm hoặc phạm vi giao dịch, với câu hỏi xử lý cụ thể.
- [ ] Vật thể chưa định danh có hồ sơ tạm, vị trí, bên giữ, người xử lý và hạn chuyển cấp kiểm được.
- [ ] Nhãn nguồn, chứng cứ, mã tạm–chính thức, quyết định và kết quả đọc sau dán nối được trong lịch sử.
- [ ] Số vật thể, số kiện xác minh và số lần in được đếm riêng; in lại/gửi lại không tạo hàng.
- [ ] Ánh xạ ghi đúng chủ hàng, biến thể, cấp bao gói, đơn vị và hiệu lực; không dùng mã gần giống để mở cổng.
- [ ] Danh mục, nhận giữ, kiểm thực tế và cấp dùng có điều kiện cùng bằng chứng riêng.
- [ ] Vật thể ngoài bảng kê hoặc hai vật thể cùng mã không bù giả phần thiếu hoặc tự được xuất dưới một danh tính.
- [ ] Bản tin cũ/ngoại tuyến/gửi lại nối đúng sự việc; báo cáo xung đột mới có người xác minh.
- [ ] Sửa ánh xạ đã dùng phải đối chiếu phạm vi tồn, vị trí, đơn bị ảnh hưởng và giữ cả quyết định cũ/sửa.
- [ ] POD, lần giao, thực thu và quỹ nộp được đối chiếu riêng; thay nhãn/danh mục không xóa chênh COD.

## Ghi nhớ khi thiết kế luồng ngoại lệ

Kết quả tốt không phải “hết thông báo lỗi”, mà là **nhận diện đúng vật thể, dùng đúng danh mục và biết phần nào còn bị chặn**. Giữ được nhãn gốc, liên kết mã, phạm vi nhận và lịch sử quyết định giúp kho xử lý từng phần mà không tạo hàng giả, không mất dấu trách nhiệm và không đẩy sai sang tồn kho, POD hoặc COD. Khi chưa đủ bằng chứng, một hồ sơ chờ có người giữ, người xử lý và bước tiếp theo rõ ràng an toàn hơn một mã được chọn cho qua cổng.

## Tài liệu tham khảo

- [GS1 GO — What is the only compulsory data on the logistic label?](https://support.gs1.org/support/solutions/articles/43000734484-what-is-the-only-compulsory-data-on-the-logistic-label-): tra cứu vai trò định danh đơn vị logistics của SSCC và quan hệ giữa quét mã với thông điệp nghiệp vụ; không suy từ mã rằng hàng đã được kiểm đủ.
- [GS1 Sweden — How transport labels work](https://gs1.se/en/guides/how-to-guides/transport-label/): tham khảo vai trò phần ký tự đọc bằng mắt khi mã vạch không đọc được và thông tin trên nhãn vận chuyển; cách nhận giữ và phê duyệt trong bài là quy tắc giả định riêng.
- [GS1 GO — What is a Global Trade Item Number (GTIN)?](https://support.gs1.org/support/solutions/articles/43000734283-what-is-a-global-trade-item-number-gtin-): phân biệt định danh mặt hàng thương mại với kiện, đồng thời tra trách nhiệm cấp mã; không coi mã nội bộ của kho là GTIN được cấp mới.
- [GS1 — EPCIS and CBV Linked Data Model, ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): đối chiếu khái niệm sự kiện, đối tượng, thời điểm và dấu vết hiệu chỉnh khi phân tích quét muộn hoặc sửa nhận diện. Các mã trạng thái, hồ sơ tạm và quy tắc tiền của ví dụ không phải schema bắt buộc do tài liệu này ban hành.
