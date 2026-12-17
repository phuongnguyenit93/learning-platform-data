# Phân biệt hai người cùng tên với một người có nhiều hồ sơ

> **Trọng tâm bài học:** Phân biệt hồ sơ của hai người cùng tên với nhiều hồ sơ của một người bằng bằng chứng định danh có nguồn và tình trạng xác minh. **Nguyên tắc cốt lõi:** Tương đồng chỉ tạo ứng viên, không cho phép gộp; khi đã xác nhận cùng người, vẫn phải phê duyệt, giữ nguồn gốc và kiểm tra riêng lịch, lượt, chỉ định, kết quả, tài chính và quyền truy cập.

## Mục tiêu học tập

- Phân loại một cặp hồ sơ thành ứng viên nghi trùng, cùng người, khác người hoặc chưa đủ căn cứ dựa trên nguồn bằng chứng.
- Thiết kế bảng quyết định có nhánh dừng khi mâu thuẫn định danh chưa được giải thích.
- Đặc tả luồng gộp giữ mã nguồn, hai lượt hợp lệ, lịch sử kết quả và trách nhiệm tài chính từng bên.
- Kiểm chứng xung đột lịch, thay đổi dữ liệu sau duyệt và yêu cầu xử lý lặp an toàn bằng dữ liệu giả lập.
- Xây dựng điều kiện nghiệm thu cho phân quyền, nhật ký, hậu kiểm tích hợp và khôi phục gộp sai.

Trong vận hành cơ sở y tế, hai hồ sơ trùng tên có thể thuộc hai người khác nhau; ngược lại, hai hồ sơ khác tên có thể thuộc cùng một người do đổi thông tin, nhập sai hoặc tiếp nhận qua nhiều kênh. Nhận diện sai có thể khiến lịch hẹn, lượt khám, chỉ định, kết quả, cấp phát thuốc hoặc viện phí của người này xuất hiện dưới người kia.

Bài học tập trung vào cách phân tích bằng chứng định danh và thiết kế luồng xác minh trước khi gộp hồ sơ. Đây là quy trình nghiệp vụ giả lập, không phải hướng dẫn chẩn đoán, điều trị hay kết luận pháp lý về giấy tờ và quyền lợi bảo hiểm. Các ngưỡng, vai trò và số tiền dưới đây là giả định học tập cần được cơ sở phê duyệt trước khi áp dụng thực tế. Tất cả mã, tên và dữ kiện tình huống đều là giả lập; không dùng dữ liệu người bệnh thật để luyện tập.

## 1. Trước hết phải phân biệt đúng đối tượng

### 1.1. Một người không đồng nghĩa với một bản ghi

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ giả lập |
|---|---|---|
| Người bệnh | Cá nhân ngoài đời mà cơ sở cần nhận diện đúng | Người giả lập An Mẫu |
| Hồ sơ người bệnh | Bản ghi định danh trong phạm vi hệ thống/cơ sở; có mã nội bộ và lịch sử thông tin | `NB-SIM-101`, `NB-SIM-118` |
| Lịch hẹn | Cam kết dự kiến về thời gian, nguồn lực và dịch vụ; có thể chưa đến khám | `LH-SIM-701` |
| Lượt khám | Một lần tiếp nhận/thực hiện nghiệp vụ khám cụ thể | `LK-SIM-801` |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ gắn với lượt và người bệnh đã xác định | `CD-SIM-901` |
| Kết quả | Nội dung đầu ra của một chỉ định; có trạng thái, người duyệt và phiên bản | `KQ-SIM-951`, phiên bản 1 |
| Khoản phải thu, thanh toán và quyền lợi bảo hiểm | Nghĩa vụ và giao dịch tài chính gắn với đối tượng nghiệp vụ tương ứng | `PT-SIM-301`, `TT-SIM-401` |

Hai hồ sơ định danh được xác nhận là của cùng một người **không có nghĩa** hai lịch hẹn hay hai lượt khám là trùng. Một người có thể có nhiều lần khám hợp lệ. Hai chỉ định cùng loại cũng có thể là hai yêu cầu khác nhau, không được xóa chỉ vì vừa gộp hồ sơ.

Ngược lại, cùng số điện thoại hoặc cùng địa chỉ không chứng minh là cùng người. Một gia đình có thể dùng chung người liên hệ; hai cơ sở có thể cấp cùng dãy số mã hồ sơ trong hai không gian mã khác nhau.

### 1.2. Bốn kết luận cần có trong nghiệp vụ

Không thiết kế quyết định theo hai nút “trùng/không trùng” ngay từ lúc phát hiện. Cần tách:

1. **Ứng viên nghi trùng:** có dấu hiệu cần kiểm tra, chưa được liên thông dữ liệu riêng tư của hai hồ sơ.
2. **Xác nhận cùng người:** có bằng chứng đủ mạnh theo chính sách cơ sở, người có thẩm quyền chấp thuận và không còn mâu thuẫn chưa xử lý.
3. **Xác nhận khác người:** đã xác minh điểm phân biệt; hai hồ sơ tiếp tục độc lập.
4. **Chưa đủ căn cứ:** chưa thể kết luận. Giữ tách hồ sơ, mở nhiệm vụ xác minh và kiểm soát rủi ro trong lúc chờ.

“Chưa đủ căn cứ” là kết quả hợp lệ. Đừng ép người tiếp nhận chọn gộp chỉ để xóa một cảnh báo.

## 2. Bằng chứng nào có giá trị, bằng chứng nào dễ gây nhầm?

### 2.1. Đọc từng thuộc tính cùng nguồn và thời điểm

| Thuộc tính | Có ích ở điểm nào? | Vì sao không được dùng riêng lẻ để kết luận? |
|---|---|---|
| Họ tên | Tạo danh sách ứng viên, hỗ trợ đối chiếu | Có người cùng tên; có lỗi dấu, đảo thứ tự, tên cũ hoặc tên nhập tắt |
| Ngày sinh và mức độ đầy đủ | Phân biệt các cá nhân, phát hiện nhập sai | Có người cùng ngày sinh; có hồ sơ chỉ biết năm sinh; không tự suy ngày/tháng còn thiếu |
| Mã định danh đã xác minh, kèm loại và đơn vị cấp | Bằng chứng mạnh khi còn giá trị và đã đối chiếu đúng người | Có thể nhập nhầm, gán nhầm hoặc thay đổi; cùng chuỗi ký tự ở loại mã khác nhau chưa chắc là cùng định danh |
| Mã hồ sơ nội bộ | Theo dõi bản ghi trong một hệ thống | Không phải định danh con người xuyên mọi cơ sở; cần cả mã đơn vị và không gian mã |
| Điện thoại/email | Liên hệ xác minh khi được phép | Có thể dùng chung, tái sử dụng, thuộc người giám hộ hoặc thay đổi |
| Địa chỉ/người liên hệ | Bổ trợ bối cảnh | Gia đình cùng địa chỉ, người bệnh chuyển nơi ở; không phải khóa định danh |
| Thông tin bảo hiểm | Đối chiếu người được bảo hiểm và đợt hiệu lực | Có thể thay đổi theo thời gian, nhập sai hoặc thuộc người khác; không tự thay cho xác minh danh tính |
| Liên kết từ hồ sơ cũ/nguồn tích hợp | Giải thích vì sao sinh bản ghi mới | Chất lượng phụ thuộc nguồn; dữ liệu đồng bộ sai có thể lặp lại cùng một lỗi |

Một thuộc tính nên có tối thiểu: giá trị, nguồn, thời điểm ghi nhận, tình trạng xác minh và người/hệ thống ghi. “Mã giống nhau” nhưng một mã được sao chép từ biểu mẫu chưa kiểm tra không tương đương với việc đối chiếu trực tiếp nguồn chứng minh phù hợp.

Không xem hai nguồn là hai bằng chứng độc lập nếu nguồn thứ hai chỉ sao chép nguồn thứ nhất. Ví dụ, ứng dụng đặt lịch và quầy tiếp nhận cùng lấy số điện thoại từ một biểu mẫu sai thì sự trùng khớp đó không tăng độ tin cậy.

### 2.2. Chuẩn hóa để tìm, không sửa lịch sử để cho giống nhau

Có thể tạo giá trị phục vụ tìm kiếm như:

- Bỏ khoảng trắng thừa; chuẩn hóa chữ hoa/chữ thường.
- So khớp tên có và không có dấu ở bước tạo ứng viên.
- Chuẩn hóa định dạng ngày sau khi biết rõ ngày, tháng, năm của nguồn.
- Chuẩn hóa định dạng điện thoại theo quy ước cơ sở, đồng thời giữ số nhập gốc và loại người liên hệ.
- So sánh mã theo bộ `loại mã + đơn vị cấp/không gian mã + giá trị`, không chỉ theo chuỗi số.

Không tự biến `01/01` được nhập mặc định thành ngày sinh đã xác minh. Không tự bỏ dấu tên trong hồ sơ hiển thị chỉ để khớp máy. Chuẩn hóa là lớp tìm kiếm; thông tin gốc, nguồn và lịch sử sửa phải còn truy vết được.

### 2.3. Tín hiệu khớp và mâu thuẫn không triệt tiêu nhau bằng phép cộng đơn giản

Ví dụ hai hồ sơ có cùng tên, cùng ngày sinh, cùng địa chỉ nhưng có hai định danh cá nhân khác nhau đã được xác minh. Không nên dùng “ba trường khớp lớn hơn một trường khác” để cho phép gộp. Mâu thuẫn trọng yếu phải đưa hồ sơ sang xác minh, dù điểm tương đồng cao.

Ngược lại, khác số điện thoại không nhất thiết là khác người. Người bệnh có thể đổi số; phải xem thời điểm và bằng chứng cập nhật. Quy tắc cần phân biệt:

- **Khác biệt giải thích được:** có chứng cứ về tên cũ, số liên hệ cũ, sửa lỗi nhập hoặc chuyển đổi mã.
- **Mâu thuẫn chưa giải thích được:** chưa biết giá trị nào đúng, nguồn nào đáng tin hoặc dữ liệu có bị gán nhầm không.
- **Bằng chứng phân biệt đã xác minh:** xác nhận hai cá nhân khác nhau, không chỉ là hai trường dữ liệu khác nhau.

## 3. Bộ tình huống nhận diện bằng dữ liệu giả lập

### 3.1. Các cặp hồ sơ độc lập

Các ca sau độc lập với nhau, không cộng dồn lịch sử hoặc viện phí giữa các ca. Mã định danh có tiền tố `SIM` chỉ là ký hiệu học tập, không mô phỏng số giấy tờ thật.

| Ca | Hồ sơ thứ nhất | Hồ sơ thứ hai | Bằng chứng bổ sung giả lập |
|---|---|---|---|
| A | `NB-SIM-101`: An Mẫu, sinh `1990-04-12`, mã định danh `SIM-ID-A01` | `NB-SIM-118`: An Mẫu, sinh `1990-04-12`, mã định danh `SIM-ID-B02` | Hai mã đã được xác minh riêng; hai cá nhân xác nhận là hai người khác nhau; cùng dùng người liên hệ `SIM-LH-GD1` |
| B | `NB-SIM-201`: Bình Mẫu, sinh `1988-09-03`, mã `SIM-ID-C03`, số liên hệ cũ `SIM-SDT-CU` | `NB-SIM-244`: Binh Mau, sinh `1988-09-03`, mã `SIM-ID-C03`, số liên hệ mới `SIM-SDT-MOI` | Người phụ trách đã đối chiếu nguồn chứng minh phù hợp, xác nhận cùng một cá nhân và có lịch sử đổi liên hệ; hai bản ghi phát sinh ở hai kênh tiếp nhận |
| C | `NB-SIM-301`: Chi Mẫu, sinh `2016-06-20`, chưa có định danh đã xác minh | `NB-SIM-355`: Chi Mẫu, sinh `2016-06-20`, chưa có định danh đã xác minh | Cùng số liên hệ người giám hộ `SIM-LH-GH1`; chưa có bằng chứng xác nhận là cùng trẻ hay hai trẻ khác nhau |
| D | `NB-SIM-401`: Dũng Mẫu, sinh `1975-11-02`, mã `SIM-ID-D04` | `NB-SIM-409`: Dũng Mẫu, sinh `1975-11-02`, mã `SIM-ID-E05` | Hai trường mã đều đang mang nhãn “đã xác minh”, nhưng nguồn ghi nhận ở bản thứ hai thiếu liên kết chứng cứ; chưa xác định lỗi nhập hay khác người |

### 3.2. Đọc kết quả đúng cách

- **Ca A: xác nhận khác người.** Giữ hai hồ sơ. Quan hệ cùng gia đình/người liên hệ không được biến thành quan hệ cùng danh tính. Khi tìm kiếm, hiển thị thêm dấu hiệu phân biệt trong phạm vi quyền của người dùng. Không mở lịch sử khám của người còn lại để người bệnh tự chọn.
- **Ca B: có căn cứ xác nhận cùng người.** Đưa vào quy trình phê duyệt gộp, chưa được xóa hồ sơ ngay. Cần kiểm tra tác động xuống lịch hẹn, lượt khám, chỉ định, kết quả và tài chính trước khi thực thi.
- **Ca C: chưa đủ căn cứ.** Không gộp theo tên, ngày sinh và số người giám hộ. Có thể cần xác minh bổ sung theo quy trình phù hợp với trẻ em/người giám hộ. Không tự tạo dữ kiện còn thiếu.
- **Ca D: mâu thuẫn cần điều tra.** Nhãn “đã xác minh” có thể sai. Dừng gộp, kiểm tra nguồn và người xác minh; không chọn giá trị có vẻ “mới hơn” để ghi đè. Sau khi có bằng chứng, kết luận có thể là khác người hoặc cùng người với một lỗi dữ liệu đã được sửa có lưu vết.

### 3.3. Bảng quyết định cho BA thống nhất với đơn vị vận hành

| Điều kiện quan sát | Kết quả tại thời điểm kiểm tra | Hành động được phép |
|---|---|---|
| Chỉ cùng tên | Ứng viên độ tin cậy thấp | Tìm thêm dấu hiệu, không gộp |
| Cùng tên, ngày sinh, liên hệ dùng chung | Có khả năng trùng nhưng chưa chứng minh | Yêu cầu xác minh theo chính sách; giữ tách khi chờ |
| Có bằng chứng phù hợp xác nhận cùng người, không còn mâu thuẫn trọng yếu | Đủ điều kiện đề nghị gộp | Lập đề nghị, xem tác động, trình người có quyền duyệt |
| Hai danh tính riêng đã được xác minh | Khác người | Đánh dấu đã phân biệt và lưu căn cứ tối thiểu |
| Mã định danh trùng nhưng thông tin khác biệt chưa giải thích | Nghi gán nhầm hoặc lỗi dữ liệu | Chặn gộp, chuyển người phụ trách xác minh |
| Mã định danh khác nhưng có hồ sơ chứng minh thay đổi/đính chính hợp lệ | Có thể cùng người | Đánh giá bằng chứng và thời gian hiệu lực; không gộp tự động |
| Nguồn tích hợp gửi lại mã đã từng được gộp | Không phải người mới chỉ vì bản ghi nguồn xuất hiện lại | Tra ánh xạ mã cũ; kiểm tra tính hợp lệ và chống tạo trùng trở lại |

Điểm tương đồng do phần mềm tính chỉ giúp xếp ưu tiên kiểm tra. Trong quy trình giả lập này, không có điểm số nào tự thay cho xác minh và phê duyệt gộp.

## 4. Luồng xử lý từ nghi trùng đến quyết định

### 4.1. Phát hiện và lập vụ việc

Nguồn phát hiện có thể là đặt lịch, tiếp nhận, tra cứu kết quả, xử lý bảo hiểm hoặc kiểm tra chất lượng dữ liệu. Lưu một mã vụ việc như `XLTR-SIM-01`, cặp hồ sơ, lý do nghi trùng, người phát hiện và thời điểm. Chưa đưa thông tin hai người lên cùng một màn hình rộng quyền chỉ vì có cảnh báo.

Khi đã có một vụ việc đang mở cho cặp hồ sơ, phản hồi tiếp theo nên bổ sung vào vụ việc đó thay vì tạo nhiều yêu cầu gộp cạnh tranh. Có thể cảnh báo hồ sơ đang được rà soát, nhưng không được mặc nhiên chặn toàn bộ hoạt động phục vụ. Cơ sở phải xác định thao tác nào tạm dừng, thao tác nào tiếp tục theo hồ sơ đã xác minh và ai có quyền giải quyết ngoại lệ.

### 4.2. Xác minh đúng người, đúng ngữ cảnh

Người được phân quyền đối chiếu dữ liệu hiện có và yêu cầu xác minh theo quy trình cơ sở. Tránh câu hỏi gợi ý tiết lộ dữ liệu của hồ sơ còn lại. Thay vì đọc lịch sử dịch vụ để hỏi “có phải của anh/chị không?”, yêu cầu cung cấp hoặc xác nhận thuộc tính định danh phù hợp rồi đối chiếu trong phạm vi được phép.

Nếu người bệnh chưa thể tự xác nhận, cần quy trình xác định người đại diện/người giám hộ và phạm vi đại diện; không xem bất kỳ người biết số điện thoại là đủ thẩm quyền. Nếu chưa xác minh được, ghi rõ trạng thái chờ, phần còn thiếu, người phụ trách và hạn xử lý theo chính sách cơ sở.

### 4.3. Kết luận trước, tác động sau

Vụ việc cần tách hai quyết định:

1. **Quyết định về danh tính:** cùng người, khác người hay chưa đủ căn cứ, căn cứ nào hỗ trợ.
2. **Quyết định về thực thi gộp:** nếu cùng người, đã rà soát các bản ghi phụ thuộc chưa, có xung đột hoặc tác vụ đang chạy cần xử lý trước không.

Một trường hợp có thể đã xác nhận cùng người nhưng chưa được thực thi gộp vì đang có cập nhật đồng thời hoặc nguồn tích hợp chưa sẵn sàng. Trạng thái này phải khác với “chưa biết có cùng người hay không”.

### 4.4. Thực thi có kiểm soát và hậu kiểm

Luồng trạng thái tham khảo:

```mermaid
flowchart TD
    A["Nghi trùng: mở vụ việc"] --> B["Đang xác minh bằng chứng"]
    B --> C{"Kết luận danh tính?"}
    C -->|Khác người| D["Giữ tách và đóng vụ việc có căn cứ"]
    C -->|Chưa đủ căn cứ| E["Chờ bổ sung; giữ giới hạn truy cập"]
    E --> B
    C -->|Cùng người| F["Rà soát tác động và chọn hồ sơ đích"]
    F --> G{"Còn xung đột chặn thực thi?"}
    G -->|Có| H["Chờ người có quyền xử lý xung đột"]
    H --> F
    G -->|Không| I["Chờ phê duyệt"]
    I -->|Từ chối hoặc cần bổ sung| F
    I -->|Được duyệt| J["Kiểm tra quyền và phiên bản trước thực thi"]
    J -->|Dữ liệu đã đổi| F
    J -->|Đủ điều kiện| K["Đang thực hiện gộp có lưu vết"]
    K -->|Thành công| L["Chờ hậu kiểm dữ liệu và tích hợp"]
    K -->|Lỗi| M["Lỗi cần khôi phục có kiểm soát"]
    L -->|Còn lỗi| M
    M --> N["Rà soát; thử lại hoặc khôi phục theo phê duyệt"]
    N --> L
    L -->|Tất cả kiểm tra đạt| O["Hoàn tất"]
```

“Lỗi cần khôi phục” không được hiển thị là “hoàn tất” chỉ vì màn hình chính đã chuyển sang một hồ sơ. Nếu các hệ thống phụ chưa cập nhật xong, trạng thái và phạm vi chưa đồng bộ phải nhìn thấy được với người phụ trách.

Các điều kiện tối thiểu trước khi thực thi:

- Đúng các hồ sơ trong đề nghị; phiên bản dữ liệu chưa đổi sau khi phê duyệt hoặc đã được rà soát lại.
- Chọn được hồ sơ đích và nguyên tắc giữ từng giá trị định danh; không chỉ chọn bản mới nhất.
- Có danh sách các bản ghi liên quan và các xung đột cần xử lý riêng.
- Không có tác vụ gộp khác đang chạy trên một trong hai hồ sơ.
- Người thực thi có quyền; phê duyệt, lý do và bằng chứng đã được ghi nhận.
- Có phương án phát hiện gộp sai, dừng lan truyền và khôi phục được kiểm soát.

## 5. Nếu là cùng người, gộp cái gì và không được tự gộp cái gì?

### 5.1. Hồ sơ đích và mã nguồn phải còn truy nguyên

Gộp hồ sơ định danh nhằm cho phép tra cứu nhất quán về một người. Không nên diễn giải thành “xóa hết bản nguồn”. Hồ sơ nguồn có thể chuyển sang trạng thái đã gộp và trỏ về hồ sơ đích; mã cũ vẫn được tra cứu trong phạm vi được phép. Người dùng không tiếp tục tạo nghiệp vụ mới lên mã đã ngừng sử dụng, trừ ngoại lệ được thiết kế rõ.

Ví dụ với ca B, giả sử cơ sở phê duyệt chọn `NB-SIM-201` làm hồ sơ đích, còn `NB-SIM-244` là mã nguồn đã gộp. Cần giữ:

- Ánh xạ `NB-SIM-244 → NB-SIM-201`, kèm ngày hiệu lực và mã vụ việc.
- Mã gốc của lịch hẹn, lượt khám, chỉ định, kết quả và giao dịch liên quan.
- Liên kết gốc lúc phát sinh và liên kết định danh hiện hành, hoặc cơ chế tương đương cho phép tái dựng nguồn gốc.
- Lịch sử lựa chọn giá trị hiển thị: trường nào giữ, trường nào sửa, căn cứ gì.

Hệ thống có thể dùng cách chuyển liên kết hoặc một lớp định danh chung. BA cần đặc tả kết quả nghiệp vụ và tính truy vết, không mặc định rằng phải sửa vật lý mọi bản ghi. Dù triển khai cách nào, không được làm mất lịch sử.

### 5.2. Tác động lên chuỗi vận hành

| Nơi chịu tác động | Sau khi xác nhận cùng người | Tuyệt đối không suy diễn |
|---|---|---|
| Đặt lịch | Kiểm tra các lịch đang hiệu lực của cả hai mã và ràng buộc thời gian/nguồn lực | Hai lịch gần nhau luôn là trùng hoặc có thể tự hủy một lịch |
| Tiếp nhận/lượt khám | Cho phép tìm đủ các lượt nhưng giữ mã lượt và trạng thái riêng | Hai lượt cùng ngày là một lượt |
| Chỉ định và thực hiện dịch vụ | Giữ quan hệ giữa lượt, chỉ định và trạng thái thực hiện | Chỉ định cùng tên dịch vụ là bản sao cần xóa |
| Kết quả | Truy vết đúng chỉ định, người duyệt, phiên bản và lịch sử phát hành | Gộp danh tính cho phép sửa nội dung hay đổi người sở hữu kết quả mà không kiểm tra |
| Cấp phát thuốc | Rà soát liên kết và trạng thái cấp phát theo quyền của bộ phận phụ trách | Gộp hồ sơ đồng nghĩa với hoàn, cấp lại hoặc thay đổi nội dung chuyên môn |
| Viện phí | Trình bày đầy đủ khoản phải thu, thu, hoàn, điều chỉnh theo giao dịch gốc | Chuyển mọi khoản thu sang một dòng, xóa lịch sử hoặc bù trừ tùy ý |
| Bảo hiểm | Giữ người được bảo hiểm, kỳ hiệu lực, lượt và trạng thái yêu cầu thanh toán | Cùng người nghĩa là mọi dịch vụ đều được cùng một bên chi trả |
| Cổng người bệnh/tích hợp | Cập nhật ánh xạ định danh và kiểm tra quyền truy cập | Ai từng truy cập hồ sơ nguồn tự động được xem mọi dữ liệu ở hồ sơ đích |

Nếu bản ghi thật sự bị gán cho **sai người**, đây không chỉ là gộp hồ sơ. Cần một vụ việc sửa gán danh tính riêng, xác minh từng bản ghi liên quan, xử lý quyền truy cập và phát hành lại thông tin nếu cần theo thẩm quyền. Không gộp hai người khác nhau để “đưa kết quả về đúng chỗ”.

### 5.3. Khi phát hiện đã gộp sai

Quy trình khôi phục phải xét cả dữ liệu phát sinh sau gộp. Không chỉ đảo một mũi tên ánh xạ:

1. Ghi nhận sự cố, giới hạn lan truyền và khóa thao tác gộp tiếp có liên quan theo phạm vi cần thiết.
2. Xác minh lại từng cá nhân và phạm vi bản ghi có thể bị ảnh hưởng.
3. Kiểm kê các lịch, lượt, chỉ định, kết quả, giao dịch và quyền truy cập phát sinh trước/sau gộp.
4. Phân công các bộ phận có thẩm quyền xác nhận cách tách/sửa từng nhóm bản ghi.
5. Khôi phục có phê duyệt, có nhật ký; kiểm tra lại hệ thống nguồn và đích.
6. Xử lý thông báo hoặc việc dữ liệu đã bị lộ sai người theo chính sách cơ sở; ghi nhận hoàn tất khi các phụ thuộc đã được kiểm tra.

Không yêu cầu nhân viên tiếp nhận tự phân loại nội dung chuyên môn để quyết định kết quả nào thuộc ai.

## 6. Sản phẩm mẫu: xử lý đầu-cuối ca cùng người

Phần này mở rộng **riêng ca B** bằng dữ liệu giả lập. Các nghiệp vụ phụ vẫn phải đi qua quy trình riêng; gộp danh tính không phải quyền thay đổi tùy ý mọi dữ liệu.

### 6.1. Hai lịch hẹn bị che khuất bởi hai mã hồ sơ

Trước gộp có:

| Mã lịch | Hồ sơ liên kết | Thời gian giả lập | Nguồn lực | Trạng thái |
|---|---|---|---|---|
| `LH-SIM-710` | `NB-SIM-201` | `2030-05-15 09:00–09:30` | `PK-SIM-01` | Đã xác nhận |
| `LH-SIM-711` | `NB-SIM-244` | `2030-05-15 09:15–09:45` | `PK-SIM-02` | Đã xác nhận |

Giả định cơ sở không cho một người có hai lịch dịch vụ yêu cầu hiện diện trong các khoảng thời gian chồng lấn. Hai lịch trên chồng lấn 15 phút. Hệ thống phải phát hiện xung đột trên danh tính đã liên kết, không chỉ trên một mã hồ sơ.

Kết quả mong đợi: tạo việc xử lý xung đột; giữ nguyên hai lịch cho đến khi người có quyền đổi/hủy theo quyết định đã xác nhận. Sau khi xử lý, lịch bị đổi hoặc hủy phải còn lịch sử, lý do và thông tin xác nhận. Không gộp hai lịch thành một lịch mất mã nguồn.

### 6.2. Gộp hai hồ sơ nhưng không gộp hai lượt

Giả sử `NB-SIM-201` có `LK-SIM-810`, còn `NB-SIM-244` có `LK-SIM-811`. Hai lượt đều hợp lệ và có chỉ định riêng.

Sau gộp:

- Tra cứu hồ sơ đích thấy cả hai lượt theo quyền truy cập.
- Từng lượt giữ mã, thời điểm, trạng thái và chỉ định của mình.
- Tra mã cũ dẫn về hồ sơ đích và cho người có quyền thấy nguồn gốc.
- Nguồn tích hợp gửi lại `NB-SIM-244` không làm sinh hồ sơ thứ ba.
- Thực thi lại cùng yêu cầu gộp không nhân đôi các lượt hoặc số dư. Đây là yêu cầu xử lý lặp an toàn, không phải tạo lại giao dịch.

Với ca A là hai người khác nhau, các hành vi “xem cả hai lượt dưới một hồ sơ” và “dùng chung tài khoản cổng người bệnh” phải bị chặn.

### 6.3. Hủy dịch vụ đã thu tiền sau khi nhận diện đúng người

Tại `LK-SIM-811` có chỉ định `CD-SIM-910`, chưa thực hiện. Giả định khoản dịch vụ được duyệt trong tình huống học tập như sau:

| Thành phần | Số tiền giả lập | Trạng thái trước hủy |
|---|---:|---|
| Giá dịch vụ | 300.000 đồng | Khoản gốc cần đối chiếu |
| Phần bên bảo hiểm chịu | 180.000 đồng | Đã chấp nhận quyền lợi, chưa chi trả tiền |
| Phần người bệnh chịu | 120.000 đồng | Người bệnh đã thanh toán đủ |
| Dư nợ người bệnh của dịch vụ | 0 đồng | Không còn phải thu |

Giả định đã có chấp thuận hủy toàn bộ, không phí hủy và đủ điều kiện hoàn toàn bộ phần người bệnh đã trả. Cơ sở cần:

1. Kiểm tra người có quyền hủy và trạng thái chưa thực hiện của đúng chỉ định `CD-SIM-910`.
2. Ghi sự kiện hủy có lý do; không xóa chỉ định hay chứng từ thu.
3. Lập điều chỉnh giảm khoản dịch vụ 300.000 đồng theo luồng tài chính tương ứng.
4. Hủy/giải phóng phần quyền lợi 180.000 đồng đang được chấp nhận theo cơ chế của bên bảo hiểm. Đây **không phải tiền hoàn cho người bệnh** vì bảo hiểm chưa trả tiền.
5. Ghi khoản phải hoàn cho người bệnh 120.000 đồng. Chỉ đánh dấu đã hoàn khi giao dịch hoàn thành công; nếu còn chờ, phải hiển thị “phải hoàn/chờ hoàn”.
6. Đối chiếu cả khoản gốc, điều chỉnh, quyền lợi và giao dịch hoàn dưới danh tính đã được xác minh, đồng thời giữ mã hồ sơ gốc của giao dịch.

Tổng trách nhiệm ban đầu là `180.000 + 120.000 = 300.000 đồng`. Sau hủy toàn bộ theo giả định, trách nhiệm còn lại của mỗi bên đối với dịch vụ là 0. Nếu hoàn thành hoàn tiền, tiền thu ròng từ người bệnh là `120.000 − 120.000 = 0 đồng`. Không hoàn 300.000 đồng cho người bệnh và không ghi một khoản hoàn bảo hiểm 180.000 đồng khi chưa hề nhận tiền đó.

Nếu quyền lợi mới ở trạng thái ước tính hoặc bảo hiểm đã thanh toán, luồng sẽ khác và phải được phân tích riêng. Không dùng kết quả gộp hồ sơ để tự xác nhận phạm vi bảo hiểm hoặc chuyển nghĩa vụ từ bên này sang bên khác.

### 6.4. Điều chỉnh kết quả có lưu vết

Giả sử `KQ-SIM-960` thuộc `CD-SIM-920` của `LK-SIM-810` đã phát hành phiên bản 1. Sau rà soát, bộ phận có thẩm quyền xác định cần đính chính **thông tin hành chính hiển thị** theo danh tính đã được xác minh; không thay đổi nội dung chuyên môn trong bài tập.

Kết quả mong đợi:

- Bản gốc và liên kết tới chỉ định vẫn truy nguyên được; không sửa âm thầm bản đã phát hành.
- Có sự kiện đính chính hoặc phiên bản 2 với lý do, người thực hiện, người duyệt và thời điểm.
- Xác định rõ bản đang có hiệu lực; bản cũ được đánh dấu đã thay thế/đính chính theo quy trình, không bị xóa khỏi lịch sử được phân quyền.
- Kiểm tra bản hiển thị, bản tải về và hệ thống nhận kết quả đều theo đúng trạng thái; có cơ chế theo dõi cập nhật chưa thành công.
- Quyền xem kết quả của tài khoản người bệnh được rà soát trước khi hiển thị dữ liệu vừa liên kết.

Nếu nghi kết quả thuộc **một người khác**, dừng luồng đính chính hành chính thông thường và chuyển vụ việc gán nhầm danh tính. Nhân viên quản lý hồ sơ không được tự sửa nội dung chuyên môn hay tự kết luận quyền sở hữu kết quả chỉ dựa vào tên trùng.

### 6.5. Hồ sơ quyết định và đầu ra nghiệm thu hoàn chỉnh

Đầu vào là **ca B**, hai lịch ở mục 6.1, hai lượt ở mục 6.2, khoản dịch vụ ở mục 6.3 và kết quả ở mục 6.4. Trong lần chạy mẫu này, vụ việc `XLTR-SIM-01` được gán cho ca B. Bổ sung các sự kiện giả lập đã được người có quyền chấp thuận: đổi `LH-SIM-711` sang `2030-05-15 10:00–10:30` tại `PK-SIM-02`; hủy toàn bộ `CD-SIM-910` và hoàn thành công 120.000 đồng; đính chính hành chính `KQ-SIM-960` thành phiên bản 2. Không thay đổi nội dung chuyên môn.

**Sản phẩm bàn giao của BA:** bộ quy tắc nghiệm thu dưới đây, dùng như một hợp đồng nghiệp vụ cho vận hành và kiểm thử. Mỗi bước lưu người thực hiện, thẩm quyền, thời điểm, lý do và tham chiếu sự kiện gốc.

| Bước | Điều kiện và thao tác được duyệt | Đầu ra cần quan sát để nghiệm thu |
|---|---|---|
| 1. Xác minh | Người quản lý định danh kiểm chứng `SIM-ID-C03`, nguồn chứng minh và lịch sử đổi liên hệ | Kết luận cùng người; ghi nguồn căn cứ, không dùng riêng tên không dấu hoặc số điện thoại |
| 2. Rà soát | Kiểm kê phụ thuộc; người phụ trách lịch xác nhận đổi `LH-SIM-711` như trên | Hai mã lịch còn nguyên; lịch mới không chồng lấn với `LH-SIM-710`; lịch cũ và lý do đổi còn trong lịch sử |
| 3. Duyệt gộp | Phê duyệt chọn `NB-SIM-201` làm đích và giữ `NB-SIM-244` là mã nguồn; kiểm tra lại phiên bản và quyền ngay trước chạy | Bản duyệt gắn đúng cặp hồ sơ, phiên bản và người duyệt; không còn mâu thuẫn trọng yếu hoặc xung đột chặn thực thi |
| 4. Thực thi | Ghi ánh xạ nguồn → đích và đối chiếu bản ghi phụ thuộc | Tra cả hai mã về một danh tính; vẫn đúng hai lượt `LK-SIM-810`, `LK-SIM-811`, không mất hay nhân đôi chỉ định |
| 5. Xử lý khoản hủy riêng | Thu ngân/kế toán và bộ phận bảo hiểm hoàn tất nghiệp vụ ở mục 6.3 theo quyền | Điều chỉnh giảm 300.000 đồng; giải phóng quyền lợi 180.000 đồng chưa chi trả; hoàn thực tế 120.000 đồng cho người bệnh; thu ròng và nghĩa vụ còn lại đều bằng 0 theo giả định |
| 6. Đính chính riêng | Bộ phận có thẩm quyền phê duyệt phiên bản 2 của `KQ-SIM-960` | Phiên bản 2 có hiệu lực; phiên bản 1 truy nguyên được; vẫn thuộc `CD-SIM-920` của `LK-SIM-810`; đủ lý do, người sửa và người duyệt |
| 7. Hậu kiểm và đóng | Các hệ thống thuộc phạm vi đã xác nhận cập nhật; kiểm tra tài khoản cổng người bệnh theo đúng danh tính và phạm vi đại diện | Chỉ hiển thị dữ liệu cho chủ thể có quyền; không còn lỗi đồng bộ; vụ việc hoàn tất với bảng đối chiếu trước/sau và nhật ký |
| 8. Gửi lại yêu cầu | Cùng mã yêu cầu gộp đã thành công được gửi lại | Trả trạng thái của lần xử lý trước; vẫn hai lượt, một khoản hoàn 120.000 đồng và một sự kiện đính chính, không thực hiện lại tác vụ đã thành công |

**Ba lựa chọn thiết kế và lý do:**

1. **Tách kết luận danh tính khỏi lệnh thực thi.** Bằng chứng cùng người không đảm bảo dữ liệu chưa thay đổi hoặc lịch đã được xử lý; hai quyết định cần bằng chứng nghiệm thu khác nhau.
2. **Giữ mã nguồn và mã nghiệp vụ ổn định.** Tích hợp gửi lại mã cũ vẫn tìm đúng người, đồng thời số lượng lượt và giao dịch có thể đối chiếu theo mã thay vì theo dòng hiển thị.
3. **Tách gộp, hủy/hoàn và đính chính thành các sự kiện có quyền riêng.** Người duyệt danh tính không tự có quyền chuyển nghĩa vụ bảo hiểm hoặc sửa kết quả; thất bại của giao dịch hoàn không bị che bằng trạng thái gộp thành công.

**Nhánh ngoại lệ:** nếu sau bước 3 mã định danh của một hồ sơ thay đổi chưa rõ căn cứ, không chạy bước 4 bằng phê duyệt cũ. Đưa về rà soát phiên bản mới và chỉ duyệt lại khi đủ căn cứ. Nếu bước 7 có hệ thống nhận kết quả chưa cập nhật, giữ trạng thái chờ hậu kiểm/lỗi cần xử lý, ghi rõ nơi chưa cập nhật; thử lại theo mã sự kiện gốc, không gộp lần nữa hay phát sinh khoản hoàn thứ hai.

## 7. Quyền truy cập và nhật ký là một phần của quyết định đúng

### 7.1. Ma trận quyền tham khảo

Các vai trò sau là thiết kế giả lập. Cơ sở cần phân quyền theo nhiệm vụ và tách người đề nghị/người phê duyệt khi phù hợp.

| Vai trò | Có thể làm trong phạm vi được giao | Không mặc nhiên được làm |
|---|---|---|
| Tiếp nhận | Tìm kiếm tối thiểu, ghi nhận nghi trùng, bổ sung thông tin định danh theo quy trình | Gộp trực tiếp, xem toàn bộ kết quả của hồ sơ ứng viên |
| Quản lý định danh/hồ sơ | So sánh bằng chứng được phép, đề nghị kết luận, lập danh sách tác động | Đổi nội dung chuyên môn, tự hoàn tiền hoặc tự chuyển quyền lợi bảo hiểm |
| Người phê duyệt gộp | Xem căn cứ và tác động cần thiết, duyệt/từ chối | Xóa lịch sử, bỏ qua mâu thuẫn chưa được giải thích |
| Bộ phận chuyên môn được phân công | Xác nhận và xử lý tác động lên chỉ định/kết quả theo thẩm quyền | Thay thế phê duyệt danh tính hoặc tài chính ngoài phạm vi quyền |
| Thu ngân/kế toán | Đối chiếu, lập/duyệt điều chỉnh và hoàn tiền theo quyền | Xem mọi dữ liệu chuyên môn chỉ vì xử lý một khoản thu |
| Bộ phận bảo hiểm | Đối chiếu người được bảo hiểm, hiệu lực, phần được duyệt và yêu cầu thanh toán | Tự gộp hồ sơ hoặc chuyển quyền lợi giữa hai người |
| Quản trị kỹ thuật | Thực hiện thao tác kỹ thuật đã được duyệt, theo dõi lỗi và đối chiếu đồng bộ | Tự kết luận hai hồ sơ là cùng người chỉ vì có quyền quản trị |
| Người bệnh/người đại diện | Xem dữ liệu được cấp quyền của đúng người và phạm vi đại diện | Kế thừa mọi quyền từ hồ sơ nguồn sang hồ sơ đích một cách tự động |

Gộp hồ sơ không được coi là phép hợp tất cả quyền truy cập. Một tài khoản từng liên kết nhầm với hồ sơ nguồn không được nhận thêm lịch sử của hồ sơ đích. Trường hợp chưa rõ quyền, giữ giới hạn truy cập và đưa vào xác minh thay vì mở rộng trước rồi sửa sau.

### 7.2. Nhật ký cần trả lời được những câu hỏi nào?

Tối thiểu cần truy ra:

- Ai phát hiện, đề nghị, xác minh, phê duyệt và thực thi; vào thời điểm nào.
- Hai hồ sơ nào, phiên bản nào được xem xét; vì sao kết luận cùng/khác/chưa rõ.
- Nguồn bằng chứng nào đã được đối chiếu, tình trạng xác minh ra sao. Không sao chép toàn bộ giấy tờ nhạy cảm vào ô ghi chú tự do nếu không cần thiết.
- Hồ sơ đích là gì; giá trị trước/sau của các trường thay đổi; mã nguồn được ánh xạ ra sao.
- Danh sách và số lượng bản ghi phụ thuộc trước/sau, các xung đột và người xử lý.
- Tác động tới tài chính, quyền lợi, quyền truy cập và các hệ thống tích hợp.
- Kết quả thực thi, lỗi, lần thử lại, hậu kiểm và sự kiện khôi phục nếu có.

Nhật ký cần được bảo vệ khỏi sửa tùy ý và chỉ người có thẩm quyền mới được xem. Lưu vết để chứng minh trách nhiệm không có nghĩa mọi nhân viên đều được đọc dữ liệu cũ.

## 8. Kiểm thử nghiệp vụ

### 8.1. Các điều kiện nghiệm thu trọng yếu

| Mã | Dữ kiện/thao tác kiểm thử | Kết quả cần quan sát |
|---|---|---|
| `KT-SIM-01` | Tìm theo tên An Mẫu của ca A | Có hai ứng viên phân biệt được trong quyền cho phép; không gộp và không lộ lịch sử của người còn lại |
| `KT-SIM-02` | Đề nghị gộp ca A dù đã xác nhận hai cá nhân khác nhau | Không cho qua luồng gộp; giữ kết luận khác người và lưu lần xử lý phù hợp |
| `KT-SIM-03` | Nhập ca C với cùng tên, ngày sinh, số giám hộ | Trạng thái chưa đủ căn cứ; không tự xác nhận cùng người |
| `KT-SIM-04` | Thực hiện gộp ca B đã được duyệt | Một hồ sơ đích được dùng cho tra cứu; mã nguồn vẫn truy nguyên; hai lượt hợp lệ vẫn riêng |
| `KT-SIM-05` | Ca B có hai lịch trong mục 6.1 | Phát hiện chồng lấn 15 phút; không tự xóa/hủy một lịch |
| `KT-SIM-06` | Ca D có hai mã mâu thuẫn, một nguồn thiếu chứng cứ | Chặn gộp và yêu cầu xác minh nguồn; không tự ưu tiên nhãn “đã xác minh” |
| `KT-SIM-07` | Tiếp nhận gọi chức năng gộp trực tiếp | Bị từ chối do thiếu quyền ở lớp kiểm soát thực thi, không chỉ ẩn nút giao diện |
| `KT-SIM-08` | Sau duyệt, một hồ sơ thay đổi định danh trước lúc thực thi | Phát hiện dữ liệu đã đổi; đưa lại rà soát thay vì dùng phê duyệt cũ một cách mù quáng |
| `KT-SIM-09` | Gửi lại cùng yêu cầu gộp/nhận lại mã nguồn đã gộp | Không nhân đôi lượt, kết quả, khoản thu; không tạo hồ sơ mới chỉ vì gửi lặp |
| `KT-SIM-10` | Hủy chỉ định đã thu tiền theo mục 6.3 | Có hủy nghiệp vụ, điều chỉnh, giải phóng quyền lợi và khoản phải hoàn đúng người; chỉ ghi đã hoàn sau thành công |
| `KT-SIM-11` | Đính chính kết quả theo mục 6.4 | Bản đang hiệu lực rõ ràng, bản gốc truy nguyên, đủ người/lý do/thời điểm; không sửa nội dung âm thầm |
| `KT-SIM-12` | Gộp xong nhưng một hệ thống phụ báo lỗi | Không báo hoàn tất toàn bộ; có danh sách lỗi và kiểm tra khi thử lại |
| `KT-SIM-13` | Tài khoản cổng người bệnh có liên kết nguồn chưa được xác minh | Không tự mở thêm dữ liệu; chuyển xác minh quyền |
| `KT-SIM-14` | Phát hiện gộp sai sau khi có giao dịch mới | Khôi phục có phân loại bản ghi phát sinh sau gộp; không chỉ đổi lại mã hồ sơ |

Các phép đối chiếu số lượng phải đặt trên mã nghiệp vụ ổn định. Ví dụ, gộp hai hồ sơ có hai lượt riêng thì sau gộp vẫn phải tra được đúng hai lượt, không phải bốn lượt do đồng bộ lặp và cũng không phải một lượt do gộp nhầm.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cùng tên, ngày sinh, điện thoại thì gộp ngay | Điện thoại gia đình bị xem là định danh cá nhân; ca A bị trộn dữ liệu giữa hai người | Sai: lấy ba trường khớp làm kết luận. Đúng: chỉ tạo ứng viên, đối chiếu bằng chứng và chặn gộp khi đã xác nhận hai cá nhân riêng |
| Bỏ qua hai mã mâu thuẫn vì phần mềm chấm điểm khớp cao | Điểm tương đồng che lấp lỗi gán danh tính; nhãn “đã xác minh” ở ca D không có nguồn được kiểm tra | Đặt quy tắc dừng cho mâu thuẫn trọng yếu; yêu cầu nguồn chứng cứ và kết luận mới trước khi trình duyệt |
| Chọn hồ sơ mới nhất rồi xóa hồ sơ nguồn và “gộp luôn” hai lượt | Nhầm người với bản ghi nghiệp vụ; mất lịch sử, tham chiếu tích hợp và căn cứ thu tiền | Giữ ánh xạ mã nguồn, chọn từng giá trị theo bằng chứng; với ca B, đối chiếu vẫn đúng hai mã lượt và mã chỉ định riêng |
| Chuyển toàn bộ quyền từ hồ sơ nguồn sang đích | Quyền gắn nhầm hoặc đại diện cũ trở thành quyền xem thêm dữ liệu | Rà soát đúng chủ thể và phạm vi đại diện trước khi mở dữ liệu; thử bằng tài khoản chưa xác minh và kiểm tra bị từ chối ở lớp thực thi |
| Hủy dịch vụ 300.000 đồng rồi hoàn cả 300.000 đồng cho người bệnh | Nhầm tổng giá với tiền người bệnh đã trả và nhầm quyền lợi được duyệt với tiền bảo hiểm đã chi | Theo mục 6.3, điều chỉnh giảm 300.000 đồng, giải phóng quyền lợi 180.000 đồng, chỉ phải hoàn 120.000 đồng; chỉ ghi đã hoàn sau xác nhận thành công |
| Sửa đè tên trên kết quả đã phát hành hoặc đổi người sở hữu chỉ vì trùng tên | Không có phiên bản, lý do hoặc thẩm quyền; người dùng không biết bản nào có hiệu lực và có thể xem nhầm dữ liệu | Đính chính hành chính theo mục 6.4 bằng sự kiện/phiên bản có duyệt; nếu nghi sai người, chuyển vụ việc gán nhầm danh tính thay vì sửa tên hoặc gộp |

## Bài thực hành

Mỗi bài là một **nhánh giả lập độc lập**. Không cộng dồn trạng thái hoàn tiền, đổi lịch hay đính chính giữa các bài hoặc lấy trạng thái cuối mục 6.5 làm đầu vào nếu đề không nêu.

### Bài 1. Đánh giá bằng chứng tại quầy tiếp nhận

`NB-SIM-501` và `NB-SIM-522` cùng tên Linh Mẫu. Hồ sơ thứ nhất ghi sinh `1995-01-08`; hồ sơ thứ hai chỉ biết năm `1995`, nhưng phần mềm nhập mặc định `1995-01-01`. Cả hai dùng liên hệ công ty `SIM-LH-CTY`; chưa có định danh đã xác minh hoặc bằng chứng về quan hệ giữa hai hồ sơ. Tên và liên hệ trên cả hai bản được sao chép từ cùng một biểu mẫu; các thuộc tính tên, ngày sinh và liên hệ đều chưa được đối chiếu xác minh.

**Đầu ra:** lập bảng gồm ba dòng bằng chứng (tên, ngày sinh, liên hệ), đánh dấu giá trị nào được xác minh/độc lập và rủi ro khi so khớp; ghi kết luận hiện tại, hành động tiếp theo và điều không được làm. Không tự điền ngày sinh đầy đủ cho hồ sơ thứ hai.

### Bài 2. Phê duyệt đã cũ trước lúc thực thi

Ca B được duyệt gộp khi `NB-SIM-201` ở phiên bản 3 và `NB-SIM-244` ở phiên bản 5. Trước lúc chạy, nguồn tích hợp cập nhật `NB-SIM-244` lên phiên bản 6, đổi mã định danh thành `SIM-ID-Z99` nhưng chưa có chứng cứ giải thích. Người tiếp nhận đề nghị bấm lại lệnh gộp cũ; chưa có thao tác gộp nào thành công.

**Đầu ra:** viết ba điều kiện nghiệm thu Given–When–Then cho: phát hiện phiên bản đổi; từ chối thao tác vượt quyền; tiếp tục sau khi bằng chứng phiên bản 6 được xác minh và có phê duyệt mới. Nêu trạng thái trong lúc chờ và thông tin phải lưu trong nhật ký.

### Bài 3. Hủy có khoản hoàn đang chờ và yêu cầu gửi lặp

Dùng đúng đầu vào tài chính mục 6.3: giá 300.000 đồng, bảo hiểm chấp nhận 180.000 đồng nhưng chưa trả, người bệnh đã trả 120.000 đồng. Hủy toàn bộ và điều chỉnh giảm 300.000 đồng đã được duyệt, ghi nhận thành công; giải phóng quyền lợi đã thành công. Yêu cầu hoàn `HT-SIM-01` đang chờ phản hồi của hệ thống thanh toán. Cùng yêu cầu được gửi lại; về sau hệ thống mới xác nhận hoàn thành công một lần.

**Đầu ra:** lập bảng hai mốc “đang chờ” và “đã xác nhận thành công”, thể hiện trách nhiệm còn lại từng bên, khoản còn phải hoàn, số đã hoàn và thu ròng từ người bệnh. Viết thêm quy tắc xử lý yêu cầu gửi lại trong lúc chờ; không tự coi thiếu phản hồi là thất bại chắc chắn hoặc là thành công.

### Bài 4. Thiết kế hậu kiểm có ngoại lệ tích hợp và quyền truy cập

Ca B đã xác minh và duyệt đúng quyền. Hai lịch đã được người có quyền đổi để không chồng lấn; hai lượt vẫn hợp lệ. Ánh xạ `NB-SIM-244 → NB-SIM-201` đã ghi thành công. `KQ-SIM-960` đã được đính chính hành chính, phiên bản 2 có hiệu lực, nhưng hệ thống nhận kết quả chưa xác nhận cập nhật. Tài khoản `TK-SIM-01` từng liên kết hồ sơ nguồn chưa được xác minh danh tính. Chưa có yêu cầu hủy dịch vụ hoặc hoàn tiền trong nhánh này.

**Đầu ra:** viết ít nhất sáu điều kiện Given–When–Then bao phủ: tra mã cũ; bảo toàn hai lượt; chặn mở thêm dữ liệu cho `TK-SIM-01`; trạng thái chưa hoàn tất toàn bộ; thử lại cập nhật kết quả không nhân bản; đóng vụ việc sau khi hậu kiểm đạt. Kèm danh sách bằng chứng cần có để đóng. Không đưa khoản hoàn 120.000 đồng từ nhánh khác vào bài này.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Bằng chứng | Đánh giá | Hệ quả cho quyết định |
|---|---|---|
| Tên Linh Mẫu | Chưa xác minh, cùng một nguồn sao chép nên không độc lập | Chỉ dùng tìm ứng viên; hai lần xuất hiện không phải hai chứng cứ |
| Ngày sinh | Một bản có ngày đầy đủ nhưng chưa xác minh; bản kia thực chất chỉ có năm | Không coi `1995-01-01` là ngày sinh thật; giữ độ chính xác đến năm và nguồn của giá trị mặc định |
| Liên hệ công ty | Dùng chung, chưa chứng minh thuộc riêng một người và không độc lập với biểu mẫu gốc | Không làm khóa định danh hoặc căn cứ gộp |

Kết luận: ứng viên nghi trùng, **chưa đủ căn cứ kết luận cùng hay khác người**. Người phụ trách định danh cần đối chiếu nguồn phù hợp theo chính sách, ghi trạng thái chờ và bằng chứng còn thiếu. Không gộp, không tự hoàn thiện ngày sinh và không mở lịch sử hồ sơ còn lại để dò hỏi, vì các tín hiệu hiện có không xác nhận danh tính cá nhân.

**Bài 2.**

1. Given bản duyệt gắn phiên bản 3/5; When hệ thống thấy nguồn hiện tại là phiên bản 6 với mã mới chưa giải thích; Then dừng trước thực thi, chuyển rà soát và không tạo ánh xạ từ phê duyệt cũ. Cần kiểm tra lại vì bằng chứng phê duyệt không còn khớp dữ liệu hiện tại.
2. Given người tiếp nhận không có quyền gộp; When gửi lại lệnh; Then lớp thực thi từ chối và lưu lần từ chối theo chính sách, không chỉ ẩn nút. Chức năng gửi trực tiếp vẫn có thể xảy ra ngoài giao diện.
3. Given đã xác minh nguồn thay đổi, kết luận vẫn cùng người và có phê duyệt mới gắn phiên bản hiện hành; When người có quyền thực thi và kiểm tra lại phiên bản đạt; Then mới cho gộp, giữ lịch sử giá trị trước/sau. Không mặc định kết luận này trước khi xác minh.

Trong lúc chờ: ghi “đã có căn cứ trước đây, đang rà soát thay đổi/chưa đủ điều kiện thực thi”; giữ tách hồ sơ. Nhật ký lưu mã vụ việc, phiên bản 3/5/6, sự kiện nguồn cập nhật, mã cũ/mới theo quyền, người yêu cầu, kết quả kiểm tra, lý do dừng và tham chiếu phê duyệt mới nếu có.

**Bài 3.** Đơn vị: đồng. “Thu ròng” ở đây là tiền thực tế đã thu trừ tiền hoàn **đã thành công**, không phải nghĩa vụ sau điều chỉnh.

| Mốc | Người bệnh còn chịu | Bảo hiểm còn chịu | Còn phải hoàn người bệnh | Đã hoàn người bệnh | Thu ròng từ người bệnh |
|---|---:|---:|---:|---:|---:|
| Đang chờ phản hồi | 0 | 0 | 120.000 | 0 | 120.000 |
| Xác nhận hoàn thành công | 0 | 0 | 0 | 120.000 | 0 |

Nghĩa vụ của hai bên đã về 0 do hủy/điều chỉnh, nhưng tiền chưa về tay người bệnh khi còn chờ. Bảo hiểm chưa trả nên tiền hoàn cho bảo hiểm là 0; chỉ giải phóng 180.000 đồng quyền lợi. Gửi lại `HT-SIM-01` phải tra trạng thái giao dịch gốc và đối soát với hệ thống thanh toán trước khi thử lại theo cơ chế chống xử lý trùng. Không tạo yêu cầu hoàn độc lập thứ hai, vì phản hồi trễ vẫn có thể xác nhận lần đầu đã thành công.

**Bài 4.** Một bộ điều kiện đạt yêu cầu:

1. Given ánh xạ đã thành công; When người có quyền tra `NB-SIM-244`; Then tìm được `NB-SIM-201` cùng nguồn gốc, không sinh hồ sơ thứ ba.
2. Given hai lượt hợp lệ trước gộp; When đối chiếu sau gộp; Then vẫn có đúng `LK-SIM-810` và `LK-SIM-811`, mỗi lượt giữ chỉ định riêng, vì gộp danh tính không hợp nhất lượt.
3. Given `TK-SIM-01` chưa xác minh quyền; When đăng nhập sau gộp; Then không nhận thêm lịch sử/kết quả của đích và được chuyển xác minh, tránh mở rộng quyền từ một liên kết chưa đáng tin.
4. Given hệ thống nhận kết quả chưa xác nhận phiên bản 2; When xem trạng thái vụ việc; Then hiển thị chờ hậu kiểm/lỗi cần xử lý cùng hệ thống bị ảnh hưởng, không báo hoàn tất toàn bộ.
5. Given sự kiện đính chính gốc đã tồn tại; When thử lại đồng bộ; Then cập nhật đúng phiên bản 2 theo mã sự kiện, không tạo phiên bản 3 hay gộp lại. Phiên bản 1 vẫn truy nguyên được để kiểm tra nguồn gốc.
6. Given tích hợp đã xác nhận phiên bản 2, đối chiếu dữ liệu đạt và quyền tài khoản đã có quyết định xử lý; When người có quyền hậu kiểm; Then đóng vụ việc với bằng chứng. Quyết định quyền có thể là tiếp tục không cấp quyền cho `TK-SIM-01`, không cần mở quyền để đóng.

Bộ bằng chứng gồm phê duyệt và phiên bản dữ liệu nguồn, ánh xạ, danh sách hai mã lượt, lịch sử đổi lịch đã được duyệt, bản gốc/đính chính và xác nhận từ hệ thống nhận, kết quả kiểm tra quyền, nhật ký lỗi/thử lại và người hậu kiểm. Nhánh này không phát sinh hủy/hoàn nên không ghi khoản hoàn nào.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng dữ kiện giả lập trong bài, chưa xem phần tự đối chiếu:

1. Vì sao ca A được kết luận khác người dù cùng tên, ngày sinh và liên hệ? Nếu chỉ có ba trường khớp mà chưa có bằng chứng bổ sung, kết luận sẽ là gì?
2. Ca B đã xác nhận cùng người. Hãy liệt kê những việc còn phải làm trước khi báo gộp hoàn tất; phân biệt việc nào là gộp định danh, việc nào là xử lý xung đột phụ thuộc.
3. Nếu một hệ thống dùng tên không dấu và số điện thoại làm khóa duy nhất, ca nào trong bộ dữ kiện có thể bị xử lý sai? Đề xuất cách phản hồi khi gặp nhiều ứng viên.
4. Với dịch vụ 300.000 đồng ở mục 6.3, trước khi giao dịch hoàn tiền thành công, báo cáo được ghi “người bệnh đã nhận lại 120.000 đồng” không? Bảo hiểm phải nhận lại bao nhiêu tiền theo đúng giả định?
5. Khi chỉ phát hiện sai tên hiển thị trên kết quả đã phát hành, vì sao không cho nhân viên tiếp nhận sửa trực tiếp bản kết quả? Nếu nghi thuộc sai người thì luồng phải thay đổi thế nào?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Ca A có bằng chứng xác nhận hai cá nhân và hai định danh riêng; số liên hệ là của gia đình. Nếu chỉ có các trường khớp thì mới là nghi trùng, không đủ để xác nhận cùng người.
2. Cần chọn hồ sơ đích, giữ nguồn gốc, duyệt đúng quyền, kiểm tra dữ liệu đồng thời, thực thi và hậu kiểm các phụ thuộc/tích hợp/quyền truy cập. Giữ hai lượt và ánh xạ mã là việc định danh; xử lý hai lịch chồng lấn, điều chỉnh tài chính hay đính chính kết quả là các quy trình liên quan, không được tự làm chỉ vì có lệnh gộp.
3. Ca A có thể bị gộp nhầm; ca C không đủ bằng chứng nhưng có thể bị khẳng định sai. Ca B cũng có thể không được tìm thấy nếu chỉ so khớp số liên hệ mới/cũ theo đúng chuỗi. Cần tìm ứng viên theo nhiều dấu hiệu, trình bày thông tin phân biệt tối thiểu và chuyển xác minh; không chọn ứng viên đầu tiên.
4. Chưa được ghi đã nhận lại; phải thể hiện chờ hoàn 120.000 đồng. Bảo hiểm chưa chi trả nên không có tiền hoàn lại bảo hiểm trong ca này; phải giải phóng/hủy phần quyền lợi 180.000 đồng theo quy trình.
5. Kết quả đã phát hành cần thẩm quyền đính chính, phiên bản/sự kiện điều chỉnh và lưu vết. Nếu nghi sai người, phải chuyển xác minh gán nhầm danh tính và rà soát từng bản ghi liên quan, không chỉ sửa tên hoặc gộp hồ sơ.

</details>

## Checklist nghiệm thu

- [ ] Cặp hồ sơ có kết luận cùng người/khác người/chưa đủ căn cứ cùng nguồn bằng chứng; không dùng riêng tên hay điện thoại để gộp.
- [ ] Thử ca A và C: giữ tách hồ sơ, không lộ lịch sử người khác hoặc tự xác nhận cùng người.
- [ ] Thử ca D và thay đổi phiên bản sau duyệt: gộp bị chặn tới khi mâu thuẫn được xác minh và quyết định được rà soát lại.
- [ ] Hồ sơ đích, giá trị giữ lại và ánh xạ mã nguồn được duyệt; tra mã cũ không tạo thêm hồ sơ hay mất nguồn gốc.
- [ ] Hai lượt hợp lệ của ca B vẫn đúng hai mã; chỉ định và kết quả không bị xóa, hợp nhất hoặc nhân đôi khi gửi lặp.
- [ ] Phát hiện lịch chồng lấn 15 phút theo danh tính đã liên kết; đổi/hủy lịch chỉ sau xác nhận đúng quyền và có lịch sử.
- [ ] Ca hủy mục 6.3 giữ giao dịch gốc; tách giảm 300.000 đồng, quyền lợi 180.000 đồng và khoản phải hoàn 120.000 đồng; không ghi đã hoàn khi còn chờ.
- [ ] Đính chính kết quả giữ bản gốc, bản hiệu lực, liên kết chỉ định, người/lý do/thời điểm; nghi sai người đi luồng gán nhầm danh tính.
- [ ] Thử quyền bằng vai trò tiếp nhận và tài khoản cổng chưa xác minh: thao tác gộp/xem thêm dữ liệu bị từ chối ở lớp thực thi.
- [ ] Hệ thống phụ lỗi được liệt kê trong trạng thái hậu kiểm; gửi lại sự kiện không gộp lần nữa, hoàn lần hai hay tạo kết quả mới ngoài ý định.
- [ ] Nhật ký truy được đề nghị, bằng chứng, phê duyệt, thực thi, trước/sau và hậu kiểm; người không có quyền không sửa hoặc xem tùy ý.
- [ ] Kịch bản gộp sai có kiểm kê cả dữ liệu phát sinh sau gộp, phân công xác minh từng nhóm và khôi phục theo phê duyệt.

## Tổng kết

**Điểm chốt:** dùng mức độ giống nhau để tìm hồ sơ cần kiểm tra, dùng bằng chứng đã xác minh để kết luận danh tính, rồi dùng quy trình có phê duyệt và lưu vết để xử lý tác động. Cùng tên không đủ để gộp; cùng người cũng không đủ để tự gộp lịch, lượt, dịch vụ, kết quả hay tiền của các giao dịch khác nhau.

## Tài liệu tham khảo

Các nguồn sau cung cấp khái niệm và chuẩn tham chiếu; bảng quyền, ngưỡng xác minh, vai trò và số tiền trong bài là thiết kế giả lập, không phải quy định mặc định của các chuẩn hoặc quy định bảo hiểm Việt Nam.

1. [HL7 FHIR R4, Patient, mục 8.1.4–8.1.5](https://hl7.org/fhir/R4/patient.html)  
   Tra phân biệt mã tài nguyên với định danh người bệnh và cách liên kết các hồ sơ cùng người bằng `Patient.link`, gồm quan hệ `replaced-by`/`replaces`; liên kết không tự đặc tả mọi tác động lên dữ liệu phụ thuộc.
2. [IHE Patient Master Identity Registry (PMIR), Volume 1](https://profiles.ihe.net/ITI/PMIR/volume-1.html)  
   Tra khái niệm danh tính chủ, chính sách xác định đúng danh tính theo từng miền và luồng gộp truyền tới bên quản lý dữ liệu; việc xử lý tham chiếu từ dữ liệu khác cần được đặc tả thêm theo phạm vi triển khai.
3. [ONC, Patient Identity and Patient Record Matching](https://healthit.gov/standards-and-technology/patient-identity-and-patient-record-matching/)  
   Tra tổng quan đối sánh người bệnh trong và giữa các hệ thống, sử dụng nhiều thuộc tính nhân khẩu như tên, ngày sinh, điện thoại và địa chỉ thay vì đồng nhất tên với một người duy nhất.
